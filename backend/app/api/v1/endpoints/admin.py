"""
Asosiy admin paneli: do'konlar va to'lovlar.

Asosiy admin (`is_superadmin=True`) — tizim egasi. U kassada ishlamaydi:
uning hisobi xizmat do'koniga bog'langan (u faqat `store_id` majburiy
bo'lgani uchun bor) va ro'yxatlarda ko'rinmaydi. Admin quyidagilarni
qiladi:

  * do'kon ochadi (turini tanlab — kategoriyalar va birliklar shundan),
    uning egasiga email va parol beradi;
  * do'konni bloklaydi / faollashtiradi yoki butunlay o'chiradi;
  * to'lovni belgilaydi — do'kon Premium tarifga o'tadi va muddati
    to'langan oylar soniga uzayadi.
"""

import calendar
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import deps
from app.core.config import settings
from app.core.permissions import default_permissions
from app.core.security import generate_referral_code, get_password_hash
from app.core.store_types import STORE_TYPES, get_store_type, serialize_type
from app.db.session import get_db
from app.models.catalog import Category, Product
from app.models.store import Store, Subscription
from app.models.user import RefreshToken, User
from app.schemas.admin import (
    AdminSummary,
    PaymentCreate,
    PaymentOut,
    StoreAdminOut,
    StoreCreate,
    StoreTypeOut,
    StoreUpdate,
)
from app.schemas.common import Message
from app.services.stores import add_type_categories

router = APIRouter()


# Asosiy admin(lar)ning xizmat do'konlari — ro'yxatlarda ko'rinmaydi va
# ularni o'chirib yoki bloklab bo'lmaydi.
SYSTEM_STORE_IDS = select(User.store_id).where(User.is_superadmin.is_(True))


# --- Ma'lumotnoma -------------------------------------------------------------
@router.get("/store-types", response_model=list[StoreTypeOut])
async def list_store_types(_: deps.CurrentSuperadmin):
    """Do'kon turlari — har birining kategoriyalari va birliklari bilan."""
    return [serialize_type(t) for t in STORE_TYPES.values()]


@router.get("/summary", response_model=AdminSummary)
async def summary(_: deps.CurrentSuperadmin, db: AsyncSession = Depends(get_db)):
    """Panel tepasidagi raqamlar."""
    stores = (
        await db.execute(select(Store).where(Store.id.not_in(SYSTEM_STORE_IDS)))
    ).scalars().all()
    statuses = [plan_status(s) for s in stores]

    month_start = date.today().replace(day=1)
    paid = Subscription.status == "paid"
    revenue_total = await db.scalar(
        select(func.coalesce(func.sum(Subscription.amount), 0)).where(paid)
    )
    revenue_month = await db.scalar(
        select(func.coalesce(func.sum(Subscription.amount), 0)).where(
            paid,
            Subscription.paid_at
            >= datetime.combine(month_start, datetime.min.time(), tzinfo=timezone.utc),
        )
    )

    return AdminSummary(
        stores_total=len(stores),
        stores_active=sum(1 for s in stores if s.is_active),
        stores_blocked=sum(1 for s in stores if not s.is_active),
        premium=statuses.count("premium"),
        trial=statuses.count("trial"),
        expired=statuses.count("expired"),
        free=statuses.count("free"),
        revenue_month=Decimal(revenue_month or 0),
        revenue_total=Decimal(revenue_total or 0),
        premium_monthly_price=settings.PREMIUM_MONTHLY_PRICE,
    )


# --- Do'konlar ----------------------------------------------------------------
@router.get("/stores", response_model=list[StoreAdminOut])
async def list_stores(_: deps.CurrentSuperadmin, db: AsyncSession = Depends(get_db)):
    stores = (
        await db.execute(
            select(Store)
            .where(Store.id.not_in(SYSTEM_STORE_IDS))
            .order_by(Store.created_at.desc())
        )
    ).scalars().all()
    return [await _to_out(db, s) for s in stores]


@router.post("/stores", response_model=StoreAdminOut, status_code=status.HTTP_201_CREATED)
async def create_store(
    payload: StoreCreate,
    _: deps.CurrentSuperadmin,
    db: AsyncSession = Depends(get_db),
):
    """
    Do'kon va uning egasini yaratadi.

    Ega darhol kira oladi (email tasdiqlash bosqichi yo'q): hisobni
    admin o'zi ochib beryapti, egasi esa parolni undan oladi.
    """
    taken = await db.scalar(select(User.id).where(User.email == payload.owner_email))
    if taken:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{payload.owner_email} allaqachon ro'yxatdan o'tgan",
        )

    trial = payload.trial_days > 0
    store = Store(
        name=payload.name.strip(),
        store_type=payload.store_type,
        phone=payload.phone,
        address=payload.address,
        currency=payload.currency,
        plan="trial" if trial else "free",
        plan_expires_at=date.today() + timedelta(days=payload.trial_days) if trial else None,
        referral_code=generate_referral_code(),
    )
    db.add(store)
    await db.flush()

    db.add(
        User(
            store_id=store.id,
            full_name=payload.owner_full_name.strip(),
            email=payload.owner_email,
            phone=payload.owner_phone,
            hashed_password=get_password_hash(payload.owner_password),
            is_owner=True,
            email_verified=True,
            permissions=default_permissions(),
        )
    )

    if payload.with_categories:
        await add_type_categories(db, store.id, store.store_type)

    await db.commit()
    await db.refresh(store)
    return await _to_out(db, store)


@router.patch("/stores/{store_id}", response_model=StoreAdminOut)
async def update_store(
    store_id: int,
    payload: StoreUpdate,
    _: deps.CurrentSuperadmin,
    db: AsyncSession = Depends(get_db),
):
    store = await _get_store(db, store_id)
    data = payload.model_dump(exclude_unset=True)

    for field in ("name", "phone", "address", "is_active"):
        if field in data:
            setattr(store, field, data[field])

    new_type = data.get("store_type")
    if new_type and new_type != store.store_type:
        store.store_type = new_type
        # Eski kategoriyalar o'chirilmaydi — ularda tovarlar bo'lishi
        # mumkin. Faqat yangi turning yetishmaganlari qo'shiladi.
        if payload.add_type_categories:
            await add_type_categories(db, store.id, new_type)

    if payload.owner_password:
        owner = await _owner_of(db, store.id)
        if not owner:
            raise HTTPException(status_code=404, detail="Do'kon egasi topilmadi")
        owner.hashed_password = get_password_hash(payload.owner_password)
        # Eski parol bilan ochilgan seanslar yopiladi.
        await db.execute(
            RefreshToken.__table__.delete().where(RefreshToken.user_id == owner.id)
        )

    await db.commit()
    await db.refresh(store)
    return await _to_out(db, store)


@router.delete("/stores/{store_id}", response_model=Message)
async def delete_store(
    store_id: int,
    _: deps.CurrentSuperadmin,
    db: AsyncSession = Depends(get_db),
    confirm: str = Query(..., description="Tasdiq uchun do'kon nomi aynan shunday yoziladi"),
):
    """
    Do'konni BUTUNLAY o'chiradi: tovarlar, savdo tarixi, xodimlar,
    to'lovlar — hammasi (`ON DELETE CASCADE`). Qaytarib bo'lmaydi.

    Tasodifiy bosishdan himoya: so'rovda do'kon nomi aynan yozilishi
    kerak. Vaqtincha to'xtatish uchun o'chirish emas, bloklash kerak.
    """
    store = await _get_store(db, store_id)
    if confirm.strip() != store.name.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tasdiqlash uchun do'kon nomini aynan yozing",
        )

    name = store.name
    await db.execute(delete(Store).where(Store.id == store.id))
    await db.commit()
    return Message(detail=f"«{name}» do'koni o'chirildi")


# --- To'lovlar ----------------------------------------------------------------
@router.get("/payments", response_model=list[PaymentOut])
async def list_payments(
    _: deps.CurrentSuperadmin,
    db: AsyncSession = Depends(get_db),
    store_id: int | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
):
    stmt = (
        select(Subscription, Store.name)
        .join(Store, Store.id == Subscription.store_id)
        .order_by(Subscription.created_at.desc())
        .limit(limit)
    )
    if store_id:
        stmt = stmt.where(Subscription.store_id == store_id)
    rows = (await db.execute(stmt)).all()
    return [_payment_out(sub, name) for sub, name in rows]


@router.post(
    "/stores/{store_id}/payments",
    response_model=PaymentOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_payment(
    store_id: int,
    payload: PaymentCreate,
    _: deps.CurrentSuperadmin,
    db: AsyncSession = Depends(get_db),
):
    """
    To'lovni belgilash: do'kon Premium'ga o'tadi va muddati uzayadi.

    Yangi davr joriy muddat tugagan kundan boshlanadi (sinov yoki
    oldingi to'lov hali tugamagan bo'lsa, o'sha kunlar yo'qolmaydi),
    muddat o'tib ketgan bo'lsa — bugundan.
    """
    store = await _get_store(db, store_id)

    today = date.today()
    current = store.plan_expires_at
    starts = current if current and current >= today and store.plan in ("trial", "premium") else today
    ends = add_months(starts, payload.months)

    sub = Subscription(
        store_id=store.id,
        plan="premium",
        months=payload.months,
        amount=payload.amount,
        currency=store.currency,
        starts_at=starts,
        ends_at=ends,
        status="paid",
        payment_ref=(payload.payment_ref or "").strip() or None,
        paid_at=datetime.now(timezone.utc),
    )
    db.add(sub)

    store.plan = "premium"
    store.plan_expires_at = ends
    await db.commit()
    await db.refresh(sub)
    return _payment_out(sub, store.name)


@router.post("/payments/{payment_id}/cancel", response_model=PaymentOut)
async def cancel_payment(
    payment_id: int,
    _: deps.CurrentSuperadmin,
    db: AsyncSession = Depends(get_db),
):
    """
    Xato belgilangan to'lovni bekor qilish.

    Do'kon muddati qolgan to'lovlardan qayta hisoblanadi: eng oxirgi
    tugash sanasi. To'langan davr qolmasa — do'kon bepul tarifga tushadi.
    """
    sub = await db.get(Subscription, payment_id)
    if not sub:
        raise HTTPException(status_code=404, detail="To'lov topilmadi")
    if sub.status == "canceled":
        raise HTTPException(status_code=400, detail="To'lov allaqachon bekor qilingan")

    sub.status = "canceled"
    await db.flush()

    store = await db.get(Store, sub.store_id)
    last_end = await db.scalar(
        select(func.max(Subscription.ends_at)).where(
            Subscription.store_id == store.id, Subscription.status == "paid"
        )
    )
    if last_end:
        store.plan = "premium"
        store.plan_expires_at = last_end
    else:
        store.plan = "free"
        store.plan_expires_at = None

    await db.commit()
    await db.refresh(sub)
    return _payment_out(sub, store.name)


# --- Yordamchilar -------------------------------------------------------------
def add_months(d: date, months: int) -> date:
    """31-yanvar + 1 oy = 28/29-fevral (oyning oxiriga qisiladi)."""
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def plan_status(store: Store) -> str:
    today = date.today()
    if store.plan in ("premium", "trial"):
        if store.plan_expires_at is None:
            return "premium" if store.plan == "premium" else "expired"
        if store.plan_expires_at >= today:
            return store.plan
        return "expired"
    return "free"


async def _get_store(db: AsyncSession, store_id: int) -> Store:
    """Xizmat do'koni (adminniki) bu yerdan ham ko'rinmaydi — 404."""
    store = await db.scalar(
        select(Store).where(Store.id == store_id, Store.id.not_in(SYSTEM_STORE_IDS))
    )
    if not store:
        raise HTTPException(status_code=404, detail="Do'kon topilmadi")
    return store


async def _owner_of(db: AsyncSession, store_id: int) -> User | None:
    return await db.scalar(
        select(User)
        .where(User.store_id == store_id, User.is_owner.is_(True))
        .order_by(User.id)
        .limit(1)
    )


def _payment_out(sub: Subscription, store_name: str) -> PaymentOut:
    return PaymentOut(
        id=sub.id,
        store_id=sub.store_id,
        store_name=store_name,
        plan=sub.plan,
        months=sub.months,
        amount=sub.amount,
        currency=sub.currency,
        starts_at=sub.starts_at,
        ends_at=sub.ends_at,
        status=sub.status,
        payment_ref=sub.payment_ref,
        paid_at=sub.paid_at,
        created_at=sub.created_at,
    )


async def _to_out(db: AsyncSession, store: Store) -> StoreAdminOut:
    owner = await _owner_of(db, store.id)

    async def count(model, *where):
        return int(await db.scalar(select(func.count()).select_from(model).where(*where)) or 0)

    paid = (Subscription.store_id == store.id, Subscription.status == "paid")
    paid_total = await db.scalar(
        select(func.coalesce(func.sum(Subscription.amount), 0)).where(*paid)
    )
    last_paid_at = await db.scalar(select(func.max(Subscription.paid_at)).where(*paid))

    status_ = plan_status(store)
    days_left = (
        (store.plan_expires_at - date.today()).days if store.plan_expires_at else None
    )

    return StoreAdminOut(
        id=store.id,
        name=store.name,
        store_type=store.store_type,
        store_type_label=get_store_type(store.store_type).label_uz,
        phone=store.phone,
        address=store.address,
        currency=store.currency,
        is_active=store.is_active,
        created_at=store.created_at,
        plan=store.plan,
        plan_expires_at=store.plan_expires_at,
        plan_status=status_,
        days_left=days_left,
        paid_total=Decimal(paid_total or 0),
        last_paid_at=last_paid_at,
        owner_id=owner.id if owner else None,
        owner_full_name=owner.full_name if owner else None,
        owner_email=owner.email if owner else None,
        owner_phone=owner.phone if owner else None,
        category_count=await count(Category, Category.store_id == store.id),
        product_count=await count(
            Product, Product.store_id == store.id, Product.is_active.is_(True)
        ),
        worker_count=await count(User, User.store_id == store.id, User.is_owner.is_(False)),
    )

"""Xodimlar, ruxsatlar va qurilmalar."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.core.config import settings
from app.core.permissions import (
    default_permissions,
    normalize_permissions,
    visible_permissions,
)
from app.core.security import generate_access_key
from app.db.session import get_db
from app.models.user import Device, RefreshToken, User
from app.schemas.common import Message
from app.schemas.team import (
    DeviceOut,
    PermissionInfo,
    WorkerCreate,
    WorkerKeyOut,
    WorkerOut,
    WorkerUpdate,
)

router = APIRouter()


def _key_hint(access_key: str | None) -> str | None:
    """
    Kalitning oxirgi 4 belgisi.

    To'liq kalit ro'yxatda KO'RSATILMAYDI: ekranda ochiq turgan kalitni
    yonidagi odam ham o'qiy oladi. To'liq ko'rinish faqat bir marta —
    kalit yaratilganda — beriladi.
    """
    if not access_key:
        return None
    return "···" + access_key[-4:]


@router.get("/permissions", response_model=list[PermissionInfo])
async def list_permissions(user: deps.CurrentUser):
    """
    Ruxsatlar ro'yxati — xodim formasini chizish uchun.

    Yashirin ruxsatlar (`hidden=True`) qaytmaydi: ular ko'rinadigan
    ruxsatlardan avtomatik kelib chiqadi.
    """
    return [
        PermissionInfo(
            code=p.code,
            label_uz=p.label_uz,
            label_ru=p.label_ru,
            group=p.group,
            default=p.default,
        )
        for p in visible_permissions()
    ]


@router.get("", response_model=list[WorkerOut])
async def list_workers(
    owner: deps.CurrentOwner,
    db: AsyncSession = Depends(get_db),
):
    """Xodimlar ro'yxati. Do'kon egasi ro'yxatda ko'rinmaydi."""
    result = await db.execute(
        select(User)
        .where(User.store_id == owner.store_id, User.is_owner.is_(False))
        .order_by(User.is_active.desc(), User.full_name)
    )
    workers = result.scalars().all()

    counts = {}
    if workers:
        rows = await db.execute(
            select(Device.user_id, func.count())
            .where(Device.user_id.in_([w.id for w in workers]))
            .group_by(Device.user_id)
        )
        counts = {k: int(v) for k, v in rows.all()}

    return [
        WorkerOut(
            id=w.id,
            full_name=w.full_name,
            phone=w.phone,
            role_title=w.role_title,
            permissions=normalize_permissions(w.permissions),
            device_limit=w.device_limit,
            is_active=w.is_active,
            last_login_at=w.last_login_at,
            created_at=w.created_at,
            access_key_hint=_key_hint(w.access_key),
            device_count=counts.get(w.id, 0),
        )
        for w in workers
    ]


@router.post("", response_model=WorkerKeyOut, status_code=status.HTTP_201_CREATED)
async def create_worker(
    payload: WorkerCreate,
    owner: deps.CurrentOwner,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
):
    """
    Yangi xodim.

    Javobda kalit TO'LIQ qaytadi — bu yagona marta: keyin u faqat oxirgi
    4 belgisi bilan ko'rinadi. Ega uni xodimga darhol berishi kerak;
    yo'qolsa, yangisini chiqarish mumkin.
    """
    await _check_worker_limit(db, store)

    permissions = (
        normalize_permissions(payload.permissions)
        if payload.permissions is not None
        else default_permissions()
    )

    worker = User(
        store_id=store.id,
        full_name=payload.full_name,
        phone=payload.phone,
        role_title=payload.role_title,
        permissions=permissions,
        device_limit=payload.device_limit,
        language=payload.language,
        is_owner=False,
        is_active=True,
        access_key=generate_access_key(),
    )
    db.add(worker)
    await db.commit()
    await db.refresh(worker)

    return WorkerKeyOut(
        worker_id=worker.id, full_name=worker.full_name, access_key=worker.access_key
    )


@router.patch("/{worker_id}", response_model=WorkerOut)
async def update_worker(
    worker_id: int,
    payload: WorkerUpdate,
    owner: deps.CurrentOwner,
    db: AsyncSession = Depends(get_db),
):
    worker = await _get_worker(db, owner.store_id, worker_id)
    data = payload.model_dump(exclude_unset=True)

    if "permissions" in data and data["permissions"] is not None:
        data["permissions"] = normalize_permissions(data["permissions"])

    for field, value in data.items():
        setattr(worker, field, value)

    # Xodim bloklanganda ochiq seanslari ham tugatiladi: aks holda u
    # tokeni tugaguncha ishlashda davom etardi.
    if data.get("is_active") is False:
        await db.execute(
            RefreshToken.__table__.delete().where(RefreshToken.user_id == worker.id)
        )

    await db.commit()
    await db.refresh(worker)

    count = await db.scalar(
        select(func.count()).select_from(Device).where(Device.user_id == worker.id)
    )
    return WorkerOut(
        id=worker.id,
        full_name=worker.full_name,
        phone=worker.phone,
        role_title=worker.role_title,
        permissions=normalize_permissions(worker.permissions),
        device_limit=worker.device_limit,
        is_active=worker.is_active,
        last_login_at=worker.last_login_at,
        created_at=worker.created_at,
        access_key_hint=_key_hint(worker.access_key),
        device_count=int(count or 0),
    )


@router.post("/{worker_id}/new-key", response_model=WorkerKeyOut)
async def regenerate_key(
    worker_id: int,
    owner: deps.CurrentOwner,
    db: AsyncSession = Depends(get_db),
):
    """
    Kalitni qayta chiqarish.

    Eski kalit DARHOL ishlamay qoladi va barcha qurilmalar o'chiriladi:
    kalitni qayta chiqarishning sababi odatda "eskisi begonaga tushib
    qoldi" bo'ladi, va bunda eski qurilmalar ochiq qolmasligi kerak.
    """
    worker = await _get_worker(db, owner.store_id, worker_id)

    worker.access_key = generate_access_key()
    await db.execute(Device.__table__.delete().where(Device.user_id == worker.id))
    await db.execute(
        RefreshToken.__table__.delete().where(RefreshToken.user_id == worker.id)
    )
    await db.commit()

    return WorkerKeyOut(
        worker_id=worker.id, full_name=worker.full_name, access_key=worker.access_key
    )


@router.delete("/{worker_id}", response_model=Message)
async def delete_worker(
    worker_id: int,
    owner: deps.CurrentOwner,
    db: AsyncSession = Depends(get_db),
):
    """
    Xodimni o'chirish.

    Savdo qilgan xodim BLOKLANADI, o'chirilmaydi: cheklarda "kim sotdi"
    ustuni bo'sh qolmasligi kerak, aks holda xodimlar bo'yicha hisobot
    ma'nosini yo'qotadi.
    """
    worker = await _get_worker(db, owner.store_id, worker_id)

    from app.models.sale import Sale

    sold = await db.scalar(
        select(func.count()).select_from(Sale).where(Sale.seller_id == worker.id)
    )

    await db.execute(Device.__table__.delete().where(Device.user_id == worker.id))
    await db.execute(
        RefreshToken.__table__.delete().where(RefreshToken.user_id == worker.id)
    )

    if sold:
        worker.is_active = False
        worker.access_key = None
        await db.commit()
        return Message(
            detail=(
                f"«{worker.full_name}» bloklandi va kaliti bekor qilindi "
                f"(savdo tarixi saqlanib qoladi)"
            )
        )

    name = worker.full_name
    await db.delete(worker)
    await db.commit()
    return Message(detail=f"«{name}» o'chirildi")


# --- Qurilmalar ---------------------------------------------------------------
@router.get("/{worker_id}/devices", response_model=list[DeviceOut])
async def worker_devices(
    worker_id: int,
    owner: deps.CurrentOwner,
    db: AsyncSession = Depends(get_db),
):
    worker = await _get_worker(db, owner.store_id, worker_id)
    result = await db.execute(
        select(Device)
        .where(Device.user_id == worker.id)
        .order_by(Device.last_seen_at.desc().nullslast())
    )
    return [DeviceOut.model_validate(d) for d in result.scalars().all()]


@router.delete("/devices/{device_id}", response_model=Message)
async def revoke_device(
    device_id: int,
    owner: deps.CurrentOwner,
    db: AsyncSession = Depends(get_db),
):
    """Qurilmani ro'yxatdan o'chirish — undan qayta kirib bo'lmaydi."""
    device = await db.get(Device, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Qurilma topilmadi")

    worker = await db.get(User, device.user_id)
    if not worker or worker.store_id != owner.store_id:
        raise HTTPException(status_code=404, detail="Qurilma topilmadi")

    await db.execute(
        RefreshToken.__table__.delete().where(
            RefreshToken.user_id == device.user_id,
            RefreshToken.device_uid == device.device_uid,
        )
    )
    await db.delete(device)
    await db.commit()
    return Message(detail="Qurilma o'chirildi")


@router.get("/me/devices", response_model=list[DeviceOut])
async def my_devices(
    user: deps.CurrentUser,
    meta: deps.ClientMeta,
    db: AsyncSession = Depends(get_db),
):
    """
    O'z qurilmalarim.

    Xodim ham o'zining qayerdan kirganini ko'rishi kerak — bu «Mening
    qurilmalarim» ekrani. Joriy qurilma alohida belgilanadi, xato
    o'chirib qo'ymaslik uchun.
    """
    result = await db.execute(
        select(Device)
        .where(Device.user_id == user.id)
        .order_by(Device.last_seen_at.desc().nullslast())
    )
    current = meta.get("device_uid")
    devices = []
    for d in result.scalars().all():
        out = DeviceOut.model_validate(d)
        out.is_current = bool(current and d.device_uid == current)
        devices.append(out)
    return devices


# --- Yordamchilar -------------------------------------------------------------
async def _get_worker(db: AsyncSession, store_id: int, worker_id: int) -> User:
    result = await db.execute(
        select(User).where(
            User.id == worker_id,
            User.store_id == store_id,
            User.is_owner.is_(False),
        )
    )
    worker = result.scalars().first()
    if not worker:
        raise HTTPException(status_code=404, detail="Xodim topilmadi")
    return worker


async def _check_worker_limit(db: AsyncSession, store) -> None:
    """Bepul rejadagi xodimlar soni chegarasi."""
    if store.is_premium:
        return
    count = await db.scalar(
        select(func.count())
        .select_from(User)
        .where(
            User.store_id == store.id,
            User.is_owner.is_(False),
            User.is_active.is_(True),
        )
    )
    if int(count or 0) >= settings.FREE_PLAN_MAX_WORKERS:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Bepul rejada {settings.FREE_PLAN_MAX_WORKERS} tagacha xodim "
                f"mumkin. Ko'proq xodim uchun tarifni faollashtiring."
            ),
        )

"""Cheklar: sotish, tarix, bekor qilish, kutib turgan savatlar."""

from datetime import date, datetime, time, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.db.session import get_db
from app.models.partner import Customer
from app.models.sale import HeldCart, Sale, SaleItem
from app.models.user import User
from app.schemas.common import Message, Page
from app.schemas.sale import (
    HeldCartCreate,
    HeldCartOut,
    SaleBrief,
    SaleCancel,
    SaleCreate,
    SaleItemOut,
    SaleOut,
)
from app.services import sales as sales_service

router = APIRouter()


def _to_out(sale: Sale, *, show_cost: bool, show_profit: bool) -> SaleOut:
    return SaleOut(
        id=sale.id,
        receipt_no=sale.receipt_no,
        created_at=sale.created_at,
        seller_id=sale.seller_id,
        seller_name=sale.seller.full_name if sale.seller else None,
        customer_id=sale.customer_id,
        customer_name=sale.customer.name if sale.customer else None,
        subtotal=sale.subtotal,
        discount_total=sale.discount_total,
        total=sale.total,
        payment_type=sale.payment_type,
        paid_cash=sale.paid_cash,
        paid_card=sale.paid_card,
        paid_transfer=sale.paid_transfer,
        cash_received=sale.cash_received,
        change_given=sale.change_given,
        debt_amount=sale.debt_amount,
        debt_remaining=sale.debt_remaining,
        debt_due_date=sale.debt_due_date,
        cost_total=sale.cost_total if show_cost else None,
        profit_total=sale.profit_total if show_profit else None,
        is_canceled=sale.is_canceled,
        canceled_at=sale.canceled_at,
        cancel_reason=sale.cancel_reason,
        note=sale.note,
        items=[
            SaleItemOut(
                id=i.id,
                product_id=i.product_id,
                product_name=i.product_name,
                barcode=i.barcode,
                unit=i.unit,
                qty=i.qty,
                catalog_price=i.catalog_price,
                price=i.price,
                discount=i.discount,
                total=i.total,
                cost_price=i.cost_price if show_cost else None,
                returned_qty=i.returned_qty,
            )
            for i in sale.items
        ],
    )


@router.post("", response_model=SaleOut, status_code=status.HTTP_201_CREATED)
async def create_sale(
    payload: SaleCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
):
    """
    Chekni yopish.

    Ruxsatlar, qoldiq va summalar `sales_service` ichida tekshiriladi —
    bu yerda faqat tranzaksiyani yakunlash qoladi.
    """
    sale = await sales_service.create_sale(
        db, store=store, user=user, payload=payload
    )
    await db.commit()

    # Yangi ob'ekt bog'lanishlari bilan qayta o'qiladi: javobda sotuvchi
    # va mijoz ismlari bo'lishi kerak.
    result = await db.execute(
        select(Sale)
        .options(
            selectinload(Sale.items),
            selectinload(Sale.seller),
            selectinload(Sale.customer),
        )
        .where(Sale.id == sale.id)
    )
    sale = result.scalars().one()

    return _to_out(
        sale, show_cost=deps.can_see_cost(user), show_profit=deps.can_see_profit(user)
    )


@router.get("", response_model=Page[SaleBrief])
async def list_sales(
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_view_history")),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    seller_id: Optional[int] = None,
    customer_id: Optional[int] = None,
    payment_type: Optional[str] = None,
    only_debt: bool = False,
    include_canceled: bool = False,
    q: Optional[str] = Query(default=None, description="Chek raqami yoki mijoz"),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    """Savdo tarixi."""
    stmt = (
        select(Sale)
        .options(selectinload(Sale.seller), selectinload(Sale.customer))
        .where(Sale.store_id == store.id)
    )

    if not include_canceled:
        stmt = stmt.where(Sale.is_canceled.is_(False))
    if date_from:
        stmt = stmt.where(Sale.created_at >= _day_start(date_from))
    if date_to:
        stmt = stmt.where(Sale.created_at <= _day_end(date_to))
    if seller_id:
        stmt = stmt.where(Sale.seller_id == seller_id)
    if customer_id:
        stmt = stmt.where(Sale.customer_id == customer_id)
    if payment_type:
        stmt = stmt.where(Sale.payment_type == payment_type)
    if only_debt:
        stmt = stmt.where(Sale.debt_remaining > 0)

    if q:
        term = q.strip()
        conditions = [Customer.name.ilike(f"%{term}%")]
        if term.isdigit():
            conditions.append(Sale.receipt_no == int(term))
        stmt = stmt.outerjoin(Customer, Sale.customer_id == Customer.id).where(
            or_(*conditions)
        )

    stmt = stmt.order_by(Sale.created_at.desc())

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    result = await db.execute(stmt.offset((page - 1) * size).limit(size))
    sales = result.scalars().unique().all()

    # Satrlar soni — bitta guruhlangan so'rovda. Har bir chek uchun
    # alohida COUNT ellik chekda ellik so'rov bo'lardi.
    counts = await _item_counts(db, [s.id for s in sales])
    show_profit = deps.can_see_profit(user)

    return Page[SaleBrief](
        items=[
            SaleBrief(
                id=s.id,
                receipt_no=s.receipt_no,
                created_at=s.created_at,
                seller_name=s.seller.full_name if s.seller else None,
                customer_name=s.customer.name if s.customer else None,
                total=s.total,
                payment_type=s.payment_type,
                debt_remaining=s.debt_remaining,
                profit_total=s.profit_total if show_profit else None,
                is_canceled=s.is_canceled,
                item_count=counts.get(s.id, 0),
            )
            for s in sales
        ],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.get("/{sale_id}", response_model=SaleOut)
async def get_sale(
    sale_id: int,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
):
    """
    Bitta chek.

    `can_view_history` talab qilinmaydi: kassir hozirgina yopgan chekini
    qayta chop etish uchun ocha olishi kerak, lekin butun tarixni
    ko'rmasligi mumkin. Boshqa birovning cheki ham ochiladi — chek
    raqami maxfiy ma'lumot emas, do'kon ichidagi hujjat.
    """
    sale = await _get_owned(db, store.id, sale_id)
    return _to_out(
        sale, show_cost=deps.can_see_cost(user), show_profit=deps.can_see_profit(user)
    )


@router.post("/{sale_id}/cancel", response_model=SaleOut)
async def cancel_sale(
    sale_id: int,
    payload: SaleCancel,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_sales", "can_cancel")),
):
    """Chekni bekor qilish — qoldiqlar qaytariladi."""
    sale = await _get_owned(db, store.id, sale_id)
    await sales_service.cancel_sale(db, sale=sale, user=user, reason=payload.reason)
    await db.commit()
    await db.refresh(sale, ["items", "seller", "customer"])
    return _to_out(
        sale, show_cost=deps.can_see_cost(user), show_profit=deps.can_see_profit(user)
    )


# --- Kutib turgan savatlar ----------------------------------------------------
@router.get("/held/list", response_model=list[HeldCartOut])
async def list_held(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell")),
):
    """
    Chetga qo'yilgan savatlar.

    Do'kon bo'yicha, xodim bo'yicha emas: smena almashganda yangi kassir
    oldingisining savatini davom ettira olishi kerak.
    """
    result = await db.execute(
        select(HeldCart)
        .where(HeldCart.store_id == store.id)
        .order_by(HeldCart.created_at.desc())
    )
    carts = result.scalars().all()

    # Ismlar uchun bitta qo'shimcha so'rov.
    user_ids = {c.created_by_id for c in carts if c.created_by_id}
    customer_ids = {c.customer_id for c in carts if c.customer_id}
    users = await _name_map(db, User, user_ids, "full_name")
    customers = await _name_map(db, Customer, customer_ids, "name")

    return [
        HeldCartOut(
            id=c.id,
            label=c.label,
            customer_id=c.customer_id,
            customer_name=customers.get(c.customer_id),
            items=c.items,
            total=c.total,
            created_at=c.created_at,
            created_by_name=users.get(c.created_by_id),
        )
        for c in carts
    ]


@router.post("/held", response_model=HeldCartOut, status_code=status.HTTP_201_CREATED)
async def hold_cart(
    payload: HeldCartCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell")),
):
    """
    Savatni chetga qo'yish.

    Qoldiq ZAXIRAGA OLINMAYDI: chetga qo'yilgan savat bir necha soat
    turishi mumkin, va shu vaqt ichida tovar boshqa mijozga sotilishi
    kerak. Savatni davom ettirishda qoldiq qaytadan tekshiriladi.
    """
    cart = HeldCart(
        store_id=store.id,
        created_by_id=user.id,
        customer_id=payload.customer_id,
        label=payload.label,
        items=payload.items,
        total=payload.total,
    )
    db.add(cart)
    await db.commit()
    await db.refresh(cart)

    return HeldCartOut(
        id=cart.id,
        label=cart.label,
        customer_id=cart.customer_id,
        customer_name=None,
        items=cart.items,
        total=cart.total,
        created_at=cart.created_at,
        created_by_name=user.full_name,
    )


@router.delete("/held/{cart_id}", response_model=Message)
async def drop_held(
    cart_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell")),
):
    cart = await db.get(HeldCart, cart_id)
    if not cart or cart.store_id != store.id:
        raise HTTPException(status_code=404, detail="Savat topilmadi")
    await db.delete(cart)
    await db.commit()
    return Message(detail="Savat o'chirildi")


# --- Yordamchilar -------------------------------------------------------------
async def _get_owned(db: AsyncSession, store_id: int, sale_id: int) -> Sale:
    result = await db.execute(
        select(Sale)
        .options(
            selectinload(Sale.items),
            selectinload(Sale.seller),
            selectinload(Sale.customer),
        )
        .where(Sale.id == sale_id, Sale.store_id == store_id)
    )
    sale = result.scalars().first()
    if not sale:
        raise HTTPException(status_code=404, detail="Chek topilmadi")
    return sale


async def _item_counts(db: AsyncSession, sale_ids: list[int]) -> dict[int, int]:
    if not sale_ids:
        return {}
    rows = await db.execute(
        select(SaleItem.sale_id, func.count())
        .where(SaleItem.sale_id.in_(sale_ids))
        .group_by(SaleItem.sale_id)
    )
    return {sale_id: int(count) for sale_id, count in rows.all()}


async def _name_map(db: AsyncSession, model, ids: set[int], field: str) -> dict:
    if not ids:
        return {}
    rows = await db.execute(
        select(model.id, getattr(model, field)).where(model.id.in_(ids))
    )
    return {row[0]: row[1] for row in rows.all()}


def _day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def _day_end(d: date) -> datetime:
    """
    Kunning oxiri — INKLYUZIV.

    Foydalanuvchi "31-gacha" deganda 31-kunni ham nazarda tutadi, va
    `< date_to` odatiy xatolik manbai.
    """
    return datetime.combine(d, time.max, tzinfo=timezone.utc)

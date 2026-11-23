"""Nasiya: qarzlar ro'yxati, to'lovlar, qo'lda qarz yozish."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.db.session import get_db
from app.models.partner import Customer
from app.models.sale import DebtPayment, Sale
from app.models.user import User
from app.schemas.common import Page
from app.schemas.sale import (
    DebtPaymentCreate,
    DebtPaymentOut,
    DebtSummary,
    ManualDebtCreate,
    SaleBrief,
)
from app.services import numbering, sales as sales_service

router = APIRouter()


@router.get("/summary", response_model=list[DebtSummary])
async def debts_by_customer(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell_debt", "can_view_history")),
    only_overdue: bool = False,
):
    """
    Mijozlar bo'yicha jamlangan qarz.

    Qiymat `customers.debt_total` keshidan emas, CHEKLARDAN hisoblanadi:
    kesh ro'yxatni tez chizish uchun, bu ekran esa haqiqiy holatni
    ko'rsatishi kerak. Farq chiqsa — bu keshdagi xatoning belgisi.
    """
    now = datetime.now(timezone.utc)

    # Muddati o'tgan qarz — shu yerda alohida ustun bo'lib hisoblanadi.
    # Ikkinchi so'rov o'rniga CASE: ro'yxat baribir bitta o'tishda
    # yig'iladi va mijozlar soni ortganda so'rovlar soni o'zgarmaydi.
    overdue_sum = func.sum(
        case(
            (
                Sale.debt_due_date.is_not(None) & (Sale.debt_due_date < now),
                Sale.debt_remaining,
            ),
            else_=Decimal("0"),
        )
    )

    stmt = (
        select(
            Customer.id,
            Customer.name,
            Customer.phone,
            func.sum(Sale.debt_remaining).label("debt_total"),
            overdue_sum.label("overdue_total"),
            func.count(Sale.id).label("sale_count"),
            func.min(Sale.created_at).label("oldest"),
        )
        .join(Sale, Sale.customer_id == Customer.id)
        .where(
            Customer.store_id == store.id,
            Sale.is_canceled.is_(False),
            Sale.debt_remaining > 0,
        )
        .group_by(Customer.id, Customer.name, Customer.phone)
        .order_by(func.sum(Sale.debt_remaining).desc())
    )

    if only_overdue:
        stmt = stmt.having(overdue_sum > 0)

    rows = (await db.execute(stmt)).all()
    return [
        DebtSummary(
            customer_id=row.id,
            customer_name=row.name,
            customer_phone=row.phone,
            debt_total=row.debt_total or Decimal("0"),
            overdue_total=row.overdue_total or Decimal("0"),
            sale_count=int(row.sale_count or 0),
            oldest_debt_at=row.oldest,
        )
        for row in rows
    ]


@router.get("/sales", response_model=Page[SaleBrief])
async def debt_sales(
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell_debt", "can_view_history")),
    customer_id: Optional[int] = None,
    only_overdue: bool = False,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    """Qarzi qolgan cheklar."""
    stmt = (
        select(Sale)
        .options(selectinload(Sale.seller), selectinload(Sale.customer))
        .where(
            Sale.store_id == store.id,
            Sale.is_canceled.is_(False),
            Sale.debt_remaining > 0,
        )
    )
    if customer_id:
        stmt = stmt.where(Sale.customer_id == customer_id)
    if only_overdue:
        stmt = stmt.where(
            Sale.debt_due_date.is_not(None),
            Sale.debt_due_date < datetime.now(timezone.utc),
        )

    stmt = stmt.order_by(Sale.created_at.asc())

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (await db.execute(stmt.offset((page - 1) * size).limit(size))).scalars().unique().all()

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
            )
            for s in rows
        ],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.post("/pay", response_model=DebtPaymentOut, status_code=status.HTTP_201_CREATED)
async def pay_debt(
    payload: DebtPaymentCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell_debt")),
):
    """Qarzga to'lov qabul qilish."""
    sale = await db.get(Sale, payload.sale_id)
    if not sale or sale.store_id != store.id:
        raise HTTPException(status_code=404, detail="Chek topilmadi")

    payment = await sales_service.pay_debt(
        db,
        store_id=store.id,
        sale=sale,
        user=user,
        amount=payload.amount,
        payment_type=payload.payment_type,
        note=payload.note,
    )
    await db.commit()

    return DebtPaymentOut(
        id=payment.id,
        sale_id=payment.sale_id,
        customer_id=payment.customer_id,
        amount=payment.amount,
        payment_type=payment.payment_type,
        note=payment.note,
        created_at=payment.created_at,
        received_by_name=user.full_name,
    )


@router.post("/manual", response_model=SaleBrief, status_code=status.HTTP_201_CREATED)
async def create_manual_debt(
    payload: ManualDebtCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell_debt")),
):
    """
    Qo'lda qarz yozish.

    Ichkarida SATRSIZ chek yaratiladi. Muqobil yo'l — qarz uchun alohida
    jadval — ikki xil qarz turini anglatardi va har bir hisobotda
    ikkalasini qo'shib chiqish kerak bo'lardi. Satrsiz chek esa mavjud
    mantiqning hammasidan (to'lov, tarix, hisobot) o'zgarishsiz
    foydalanadi.
    """
    customer = await db.get(Customer, payload.customer_id)
    if not customer or customer.store_id != store.id:
        raise HTTPException(status_code=404, detail="Mijoz topilmadi")

    amount = sales_service.money(payload.amount)
    receipt_no = await numbering.next_receipt_no(db, store.id)

    sale = Sale(
        store_id=store.id,
        receipt_no=receipt_no,
        seller_id=user.id,
        customer_id=customer.id,
        subtotal=amount,
        discount_total=Decimal("0"),
        total=amount,
        payment_type="debt",
        debt_amount=amount,
        debt_remaining=amount,
        debt_due_date=payload.due_date,
        # Tovar satri yo'q — tannarx ham, foyda ham noma'lum. Nolga
        # qoldiriladi, aks holda hisobotda "yo'qdan paydo bo'lgan foyda"
        # ko'rinardi.
        cost_total=Decimal("0"),
        profit_total=Decimal("0"),
        note=payload.note or "Qo'lda kiritilgan qarz",
    )
    db.add(sale)

    customer.debt_total = sales_service.money(customer.debt_total + amount)
    await db.commit()
    await db.refresh(sale)

    return SaleBrief(
        id=sale.id,
        receipt_no=sale.receipt_no,
        created_at=sale.created_at,
        seller_name=user.full_name,
        customer_name=customer.name,
        total=sale.total,
        payment_type=sale.payment_type,
        debt_remaining=sale.debt_remaining,
        is_canceled=False,
        item_count=0,
    )


@router.get("/payments", response_model=Page[DebtPaymentOut])
async def list_payments(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell_debt", "can_view_history")),
    customer_id: Optional[int] = None,
    sale_id: Optional[int] = None,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    """To'lovlar tarixi."""
    stmt = select(DebtPayment).where(DebtPayment.store_id == store.id)
    if customer_id:
        stmt = stmt.where(DebtPayment.customer_id == customer_id)
    if sale_id:
        stmt = stmt.where(DebtPayment.sale_id == sale_id)
    stmt = stmt.order_by(DebtPayment.created_at.desc())

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    payments = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size))).scalars().all()
    )

    user_ids = {p.received_by_id for p in payments if p.received_by_id}
    names = {}
    if user_ids:
        rows = await db.execute(
            select(User.id, User.full_name).where(User.id.in_(user_ids))
        )
        names = {r[0]: r[1] for r in rows.all()}

    return Page[DebtPaymentOut](
        items=[
            DebtPaymentOut(
                id=p.id,
                sale_id=p.sale_id,
                customer_id=p.customer_id,
                amount=p.amount,
                payment_type=p.payment_type,
                note=p.note,
                created_at=p.created_at,
                received_by_name=names.get(p.received_by_id),
            )
            for p in payments
        ],
        total=int(total or 0),
        page=page,
        size=size,
    )

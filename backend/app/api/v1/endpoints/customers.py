"""Mijozlar."""

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import deps
from app.db.session import get_db
from app.models.partner import Customer
from app.models.sale import Sale
from app.schemas.common import Message, Page
from app.schemas.partner import CustomerCreate, CustomerOut, CustomerUpdate

router = APIRouter()


@router.get("", response_model=Page[CustomerOut])
async def list_customers(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    q: Optional[str] = Query(default=None, description="Ism yoki telefon"),
    only_debtors: bool = False,
    only_active: bool = True,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    """
    Mijozlar ro'yxati.

    Alohida ruxsat talab qilinmaydi: nasiyaga sotayotgan kassir mijozni
    tanlashi kerak, lekin unga «Mijozlar» ekrani ochilmagan bo'lishi
    mumkin. Tahrirlash esa `can_manage_customers` talab qiladi.
    """
    stmt = select(Customer).where(Customer.store_id == store.id)

    if only_active:
        stmt = stmt.where(Customer.is_active.is_(True))
    if only_debtors:
        stmt = stmt.where(Customer.debt_total > 0)
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Customer.name.ilike(term), Customer.phone.ilike(term))
        )

    stmt = stmt.order_by(Customer.name.asc())

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    customers = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size))).scalars().all()
    )

    return Page[CustomerOut](
        items=[CustomerOut.model_validate(c) for c in customers],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.get("/{customer_id}", response_model=CustomerOut)
async def get_customer(
    customer_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
):
    """Mijoz kartochkasi — xaridlar jamlanmasi bilan."""
    customer = await _get_owned(db, store.id, customer_id)

    stats = (
        await db.execute(
            select(
                func.coalesce(func.sum(Sale.total), 0),
                func.count(Sale.id),
                func.max(Sale.created_at),
            ).where(
                Sale.customer_id == customer.id, Sale.is_canceled.is_(False)
            )
        )
    ).one()

    out = CustomerOut.model_validate(customer)
    out.total_purchases = Decimal(stats[0] or 0)
    out.purchase_count = int(stats[1] or 0)
    out.last_purchase_at = stats[2]
    return out


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_customers", "can_sell_debt")),
):
    """
    Yangi mijoz.

    `can_sell_debt` ham yetarli: nasiyaga sotayotgan kassir yangi
    xaridorni darhol qo'sha olishi kerak, aks holda savdo to'xtab
    qolardi.
    """
    customer = Customer(store_id=store.id, **payload.model_dump())
    db.add(customer)
    await db.commit()
    await db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.patch("/{customer_id}", response_model=CustomerOut)
async def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_customers")),
):
    customer = await _get_owned(db, store.id, customer_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)
    await db.commit()
    await db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.delete("/{customer_id}", response_model=Message)
async def delete_customer(
    customer_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_customers")),
):
    """
    Mijozni o'chirish.

    Qarzi bor mijoz o'chirilmaydi — qarz "hech kimga" yozilib qolardi.
    Xaridlari bo'lgan mijoz arxivga olinadi: cheklardagi bog'lanish
    uzilmasligi kerak.
    """
    customer = await _get_owned(db, store.id, customer_id)

    if customer.debt_total > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"«{customer.name}» ning {customer.debt_total} qarzi bor. "
                f"Avval qarzni yoping."
            ),
        )

    sales_count = await db.scalar(
        select(func.count()).select_from(Sale).where(Sale.customer_id == customer.id)
    )
    if sales_count:
        customer.is_active = False
        await db.commit()
        return Message(detail=f"«{customer.name}» arxivga olindi")

    name = customer.name
    await db.delete(customer)
    await db.commit()
    return Message(detail=f"«{name}» o'chirildi")


async def _get_owned(db: AsyncSession, store_id: int, customer_id: int) -> Customer:
    result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id, Customer.store_id == store_id
        )
    )
    customer = result.scalars().first()
    if not customer:
        raise HTTPException(status_code=404, detail="Mijoz topilmadi")
    return customer

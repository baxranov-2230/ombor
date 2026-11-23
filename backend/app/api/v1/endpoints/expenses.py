"""Xarajatlar."""

from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.db.session import get_db
from app.models.finance import Expense, ExpenseCategory
from app.schemas.common import Message, Page
from app.schemas.finance import (
    ExpenseCategoryCreate,
    ExpenseCategoryOut,
    ExpenseCreate,
    ExpenseOut,
    ExpenseUpdate,
)

router = APIRouter()


def _to_out(x: Expense) -> ExpenseOut:
    return ExpenseOut(
        id=x.id,
        title=x.title,
        amount=x.amount,
        category_id=x.category_id,
        category_name=x.category.name if x.category else None,
        spent_on=x.spent_on,
        payment_type=x.payment_type,
        note=x.note,
        created_by_name=x.created_by.full_name if x.created_by else None,
        created_at=x.created_at,
    )


@router.get("", response_model=Page[ExpenseOut])
async def list_expenses(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_expenses")),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    category_id: Optional[int] = None,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    stmt = (
        select(Expense)
        .options(selectinload(Expense.category), selectinload(Expense.created_by))
        .where(Expense.store_id == store.id)
    )
    if date_from:
        stmt = stmt.where(Expense.spent_on >= date_from)
    if date_to:
        stmt = stmt.where(Expense.spent_on <= date_to)
    if category_id:
        stmt = stmt.where(Expense.category_id == category_id)

    stmt = stmt.order_by(Expense.spent_on.desc(), Expense.id.desc())

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size)))
        .scalars()
        .unique()
        .all()
    )
    return Page[ExpenseOut](
        items=[_to_out(x) for x in rows],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.post("", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
async def create_expense(
    payload: ExpenseCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_expenses")),
):
    if payload.category_id is not None:
        await _check_category(db, store.id, payload.category_id)

    data = payload.model_dump()
    # Sana ko'rsatilmasa — bugun. Xarajat odatda o'sha kuni kiritiladi.
    data["spent_on"] = data.get("spent_on") or date.today()

    expense = Expense(store_id=store.id, created_by_id=user.id, **data)
    db.add(expense)
    await db.commit()

    result = await db.execute(
        select(Expense)
        .options(selectinload(Expense.category), selectinload(Expense.created_by))
        .where(Expense.id == expense.id)
    )
    return _to_out(result.scalars().one())


@router.patch("/{expense_id}", response_model=ExpenseOut)
async def update_expense(
    expense_id: int,
    payload: ExpenseUpdate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_expenses")),
):
    expense = await _get_owned(db, store.id, expense_id)
    data = payload.model_dump(exclude_unset=True)

    if data.get("category_id") is not None:
        await _check_category(db, store.id, data["category_id"])

    for field, value in data.items():
        setattr(expense, field, value)

    await db.commit()
    result = await db.execute(
        select(Expense)
        .options(selectinload(Expense.category), selectinload(Expense.created_by))
        .where(Expense.id == expense.id)
    )
    return _to_out(result.scalars().one())


@router.delete("/{expense_id}", response_model=Message)
async def delete_expense(
    expense_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_expenses")),
):
    """
    Xarajatni o'chirish.

    Bu yerda arxivlash yo'q: xarajat — mustaqil yozuv, unga hech narsa
    bog'lanmagan, va noto'g'ri kiritilgan summani hisobotda qoldirish
    foydadan ko'ra ziyon.
    """
    expense = await _get_owned(db, store.id, expense_id)
    title = expense.title
    await db.delete(expense)
    await db.commit()
    return Message(detail=f"«{title}» o'chirildi")


# --- Turkumlar ----------------------------------------------------------------
@router.get("/categories/list", response_model=list[ExpenseCategoryOut])
async def list_categories(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_expenses")),
):
    """Turkumlar — joriy oydagi summasi bilan."""
    today = date.today()
    month_start = today.replace(day=1)

    rows = (
        await db.execute(
            select(
                ExpenseCategory,
                func.coalesce(
                    func.sum(Expense.amount).filter(Expense.spent_on >= month_start), 0
                ),
            )
            .outerjoin(Expense, Expense.category_id == ExpenseCategory.id)
            .where(ExpenseCategory.store_id == store.id)
            .group_by(ExpenseCategory.id)
            .order_by(ExpenseCategory.name)
        )
    ).all()

    return [
        ExpenseCategoryOut(
            id=c.id,
            name=c.name,
            color=c.color,
            is_active=c.is_active,
            month_total=Decimal(total or 0),
        )
        for c, total in rows
    ]


@router.post(
    "/categories", response_model=ExpenseCategoryOut, status_code=status.HTTP_201_CREATED
)
async def create_category(
    payload: ExpenseCategoryCreate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_expenses")),
):
    category = ExpenseCategory(store_id=store.id, **payload.model_dump())
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return ExpenseCategoryOut(
        id=category.id,
        name=category.name,
        color=category.color,
        is_active=category.is_active,
        month_total=Decimal("0"),
    )


async def _get_owned(db: AsyncSession, store_id: int, expense_id: int) -> Expense:
    result = await db.execute(
        select(Expense).where(Expense.id == expense_id, Expense.store_id == store_id)
    )
    expense = result.scalars().first()
    if not expense:
        raise HTTPException(status_code=404, detail="Xarajat topilmadi")
    return expense


async def _check_category(db: AsyncSession, store_id: int, category_id: int) -> None:
    category = await db.get(ExpenseCategory, category_id)
    if not category or category.store_id != store_id:
        raise HTTPException(status_code=404, detail="Xarajat turkumi topilmadi")

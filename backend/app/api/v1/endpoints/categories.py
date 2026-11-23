"""Kategoriyalar."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import deps
from app.db.session import get_db
from app.models.catalog import Category, Product
from app.schemas.catalog import CategoryCreate, CategoryOut, CategoryUpdate
from app.schemas.common import Message

router = APIRouter()


@router.get("", response_model=list[CategoryOut])
async def list_categories(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    only_active: bool = True,
):
    """
    Kategoriyalar — har birida nechta tovar borligi bilan.

    Tovarlar soni bitta LEFT JOIN bilan olinadi: har bir kategoriya
    uchun alohida COUNT so'rovi yigirma kategoriyada yigirma so'rov
    degani bo'lardi.
    """
    stmt = (
        select(Category, func.count(Product.id))
        .outerjoin(
            Product,
            (Product.category_id == Category.id) & (Product.is_active.is_(True)),
        )
        .where(Category.store_id == store.id)
        .group_by(Category.id)
        .order_by(Category.sort_order.asc(), Category.name.asc())
    )
    if only_active:
        stmt = stmt.where(Category.is_active.is_(True))

    rows = (await db.execute(stmt)).all()
    return [
        CategoryOut(
            id=c.id,
            name=c.name,
            color=c.color,
            icon=c.icon,
            sort_order=c.sort_order,
            is_active=c.is_active,
            product_count=int(count or 0),
        )
        for c, count in rows
    ]


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_categories")),
):
    await _check_name_free(db, store.id, payload.name, exclude_id=None)

    category = Category(store_id=store.id, **payload.model_dump())
    db.add(category)
    await db.commit()
    await db.refresh(category)

    return CategoryOut(**payload.model_dump(), id=category.id, product_count=0)


@router.patch("/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: int,
    payload: CategoryUpdate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_categories")),
):
    category = await _get_owned(db, store.id, category_id)
    data = payload.model_dump(exclude_unset=True)

    if "name" in data:
        await _check_name_free(db, store.id, data["name"], exclude_id=category.id)

    for field, value in data.items():
        setattr(category, field, value)

    await db.commit()
    await db.refresh(category)

    count = await db.scalar(
        select(func.count())
        .select_from(Product)
        .where(Product.category_id == category.id, Product.is_active.is_(True))
    )
    return CategoryOut(
        id=category.id,
        name=category.name,
        color=category.color,
        icon=category.icon,
        sort_order=category.sort_order,
        is_active=category.is_active,
        product_count=int(count or 0),
    )


@router.delete("/{category_id}", response_model=Message)
async def delete_category(
    category_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_categories")),
):
    """
    Kategoriyani o'chirish.

    Ichidagi tovarlar O'CHMAYDI — ular kategoriyasiz qoladi
    (`ON DELETE SET NULL`). Kategoriya — guruhlash usuli, tovarning
    mavjudligi shartlaridan biri emas.
    """
    category = await _get_owned(db, store.id, category_id)

    count = await db.scalar(
        select(func.count()).select_from(Product).where(Product.category_id == category.id)
    )
    name = category.name
    await db.delete(category)
    await db.commit()

    if count:
        return Message(
            detail=f"«{name}» o'chirildi. {count} ta tovar kategoriyasiz qoldi."
        )
    return Message(detail=f"«{name}» o'chirildi")


async def _get_owned(db: AsyncSession, store_id: int, category_id: int) -> Category:
    result = await db.execute(
        select(Category).where(
            Category.id == category_id, Category.store_id == store_id
        )
    )
    category = result.scalars().first()
    if not category:
        raise HTTPException(status_code=404, detail="Kategoriya topilmadi")
    return category


async def _check_name_free(
    db: AsyncSession, store_id: int, name: str, exclude_id: int | None
) -> None:
    stmt = select(Category).where(
        Category.store_id == store_id, func.lower(Category.name) == name.lower().strip()
    )
    if exclude_id:
        stmt = stmt.where(Category.id != exclude_id)
    if (await db.execute(stmt)).scalars().first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"«{name}» nomli kategoriya allaqachon bor",
        )

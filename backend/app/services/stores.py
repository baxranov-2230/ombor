"""Do'kon turiga bog'liq amallar."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.store_types import get_store_type
from app.models.catalog import Category


async def add_type_categories(db: AsyncSession, store_id: int, store_type: str) -> int:
    """
    Do'kon turiga mos kategoriyalarni qo'shadi.

    Faqat YO'Q kategoriyalar qo'shiladi (nom bo'yicha, katta-kichik harf
    farqsiz): tur o'zgartirilganda ham, qayta chaqirilganda ham ega
    yaratgan yoki tahrirlagan kategoriyalar o'zgarmaydi va takror
    paydo bo'lmaydi. Qaytaradi: nechta qo'shildi.
    """
    existing = await db.execute(
        select(func.lower(Category.name), Category.sort_order).where(
            Category.store_id == store_id
        )
    )
    rows = existing.all()
    names = {name for name, _ in rows}
    next_order = max((order for _, order in rows), default=-1) + 1

    added = 0
    for name, color in get_store_type(store_type).categories:
        if name.lower() in names:
            continue
        db.add(
            Category(
                store_id=store_id,
                name=name,
                color=color,
                sort_order=next_order + added,
            )
        )
        added += 1
    if added:
        await db.flush()
    return added

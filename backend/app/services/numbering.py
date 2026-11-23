"""
Hujjat raqamlari.

Har bir hujjat turi do'kon ichida 1 dan boshlanadigan o'z ketma-ketligiga
ega: chek №1, kirim №1, audit №1. Postgres SEQUENCE ishlatilmaydi —
u global bo'lardi va yangi do'konning birinchi cheki №5871 bo'lib
chiqardi.

Raqam `SELECT ... FOR UPDATE` ostida olinadi: ikkita kassa bir vaqtda
sotayotganda ikkalasi ham bir xil raqamni olib qo'ymasligi kerak. Bu
qulf faqat shu do'konning bitta qatorini bloklaydi, shuning uchun
boshqa do'konlarning savdosiga ta'sir qilmaydi.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.stock import Audit, StockIn, WriteOff
from app.models.store import Store
from app.models.returns import SaleReturn, SupplierReturn
from app.models.shop import Order


async def next_receipt_no(db: AsyncSession, store_id: int) -> int:
    """
    Keyingi chek raqami.

    Do'kon qatoridagi hisoblagichni qulflab oshiradi — chek raqamlari
    uzluksiz bo'lishi kerak, "chek №41 qayerda?" degan savol javobsiz
    qolmasligi uchun.
    """
    result = await db.execute(
        select(Store).where(Store.id == store_id).with_for_update()
    )
    store = result.scalars().one()
    store.receipt_counter += 1
    return store.receipt_counter


# Hujjat turi → model. Chekdan farqli o'laroq bu hujjatlar kamdan-kam
# tuziladi, shuning uchun alohida hisoblagich ustuni saqlanmaydi:
# eng katta raqamni topib, bittaga oshirish yetarli va arzon.
_DOC_MODELS = {
    "stock_in": StockIn,
    "write_off": WriteOff,
    "audit": Audit,
    "sale_return": SaleReturn,
    "supplier_return": SupplierReturn,
    "order": Order,
}


async def next_doc_no(db: AsyncSession, store_id: int, kind: str) -> int:
    """Keyingi hujjat raqami (kirim, hisobdan chiqarish, audit, ...)."""
    model = _DOC_MODELS.get(kind)
    if model is None:
        raise ValueError(f"Noma'lum hujjat turi: {kind}")

    # `order` da ustun nomi boshqacha.
    column = model.order_no if kind == "order" else model.doc_no

    result = await db.execute(
        select(func.coalesce(func.max(column), 0)).where(model.store_id == store_id)
    )
    return int(result.scalar_one()) + 1

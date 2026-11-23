"""
Qoldiq bilan ishlash — barcha hujjatlar uchun yagona nuqta.

Nima uchun alohida modul: qoldiqni sotuv ham, kirim ham, qaytarish ham,
audit ham o'zgartiradi. Har biri buni o'zicha qilsa, "qulflashni
unutish" yoki "manfiy qoldiqni tekshirmaslik" xatosi olti joyda alohida
paydo bo'lardi. Bu yerda esa bitta joyda tuzatiladi.

Asosiy qoida: qoldiqni o'zgartirishdan oldin tovar qatori QULFLANADI
(`FOR UPDATE`). Ikkita kassa oxirgi bitta tovarni bir vaqtda sotmasligi
kerak.
"""

from decimal import Decimal
from typing import Iterable, Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import Product
from app.models.store import Store


async def lock_products(
    db: AsyncSession, store_id: int, product_ids: Iterable[int]
) -> dict[int, Product]:
    """
    Tovarlarni qulflab olib keladi.

    Identifikatorlar SARALANGAN tartibda so'raladi. Bu deadlock'ning
    oldini oladi: ikkita parallel chek bir xil ikkita tovarni teskari
    tartibda qulflashga urinsa, ikkalasi ham bir-birini kutib qotib
    qolardi. Bir xil tartib bunday vaziyatni umuman yuzaga keltirmaydi.
    """
    ids = sorted(set(int(i) for i in product_ids))
    if not ids:
        return {}

    result = await db.execute(
        select(Product)
        .where(Product.store_id == store_id, Product.id.in_(ids))
        .order_by(Product.id)
        .with_for_update()
    )
    products = {p.id: p for p in result.scalars().all()}

    missing = [i for i in ids if i not in products]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tovar topilmadi: {', '.join(map(str, missing))}",
        )
    return products


def may_go_negative(store: Store, user) -> bool:
    """
    Qoldiqdan ortiq sotishga ruxsat bormi.

    Ikki shart BIRGA bajarilishi kerak: do'kon sozlamasi buni
    umuman yoqib qo'ygan va xodimda `can_sell_negative` ruxsati bor.
    Do'kon qattiq hisob yuritayotgan bo'lsa, hech bir xodim buni
    chetlab o'tolmasligi kerak; sozlama ochiq bo'lsa ham, har bir
    kassirga bu huquq berilmasligi mumkin.
    """
    from app.core.permissions import has_permission

    return bool(store.allow_negative_stock) and has_permission(
        user, "can_sell_negative"
    )


def check_availability(
    product: Product,
    qty: Decimal,
    *,
    allow_negative: bool,
) -> None:
    """
    Yetarli qoldiq bormi.

    `allow_negative` — `may_go_negative()` allaqachon hisoblab bergan
    yakuniy javob. Bu yerda qayta tekshirilmaydi: qoida ikki joyda
    turса, "qaysi biri haqiqiy?" degan chalkashlik paydo bo'ladi.
    """
    if allow_negative:
        return
    if product.stock >= qty:
        return

    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=(
            f"«{product.name}» yetarli emas: omborda {_fmt(product.stock)} "
            f"{product.unit}, so'ralgan {_fmt(qty)} {product.unit}"
        ),
    )


def check_fractional(product: Product, qty: Decimal) -> None:
    """
    Kasrli miqdorga ruxsat bormi.

    Dona bilan sotiladigan tovarni 1.5 ta qilib sotib bo'lmaydi — bu
    deyarli har doim kiritishdagi xato (tarozidan noto'g'ri o'qildi
    yoki vergul adashib qo'yildi).
    """
    if product.allow_fractional:
        return
    if qty != qty.to_integral_value():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"«{product.name}» butun sonda sotiladi ({product.unit}). "
                f"Kasrli miqdor uchun tovar kartochkasida «kasrli miqdor» ni yoqing."
            ),
        )


def apply_delta(product: Product, delta: Decimal) -> None:
    """
    Qoldiqni o'zgartiradi. Manfiy `delta` — kamayish.

    Tekshiruvsiz: chaqiruvchi allaqachon `check_availability` ni
    o'tkazgan bo'lishi kerak. Ikki xil joyda tekshirish "qaysi biri
    haqiqiy qoida?" degan chalkashlik tug'diradi.
    """
    product.stock = (product.stock or Decimal("0")) + delta


def update_cost_price(product: Product, new_cost: Decimal, qty_in: Decimal) -> None:
    """
    Kirimdan keyin tannarxni yangilaydi — o'rtacha tortilgan qiymat bo'yicha.

    Sodda "oxirgi kirim narxi" varianti emas: omborda 100 dona eski,
    arzon tovar turganda 1 dona qimmat tovar kelsa, butun qoldiqning
    tannarxi keskin sakrab ketardi va foyda hisoboti buzilardi.

    Formula: (eski_qoldiq × eski_tannarx + kelgan × yangi_narx) / jami.
    Qoldiq manfiy yoki nol bo'lsa — shunchaki yangi narx olinadi.
    """
    old_stock = product.stock or Decimal("0")
    old_cost = product.cost_price or Decimal("0")

    if old_stock <= 0 or old_cost <= 0:
        product.cost_price = new_cost
        return

    total_qty = old_stock + qty_in
    if total_qty <= 0:
        product.cost_price = new_cost
        return

    product.cost_price = (
        (old_stock * old_cost) + (qty_in * new_cost)
    ) / total_qty
    # Pul ikki xonagacha yaxlitlanadi — bazada Numeric(14,2).
    product.cost_price = product.cost_price.quantize(Decimal("0.01"))


def is_low_stock(product: Product, store_threshold: Decimal) -> bool:
    """
    Tovar tugayaptimi.

    Tovarning o'z chegarasi bo'lsa — o'shanisi, bo'lmasa do'kon
    sozlamasidagi umumiy qiymat.
    """
    threshold = product.low_stock_threshold
    if threshold is None:
        threshold = store_threshold
    return (product.stock or Decimal("0")) <= (threshold or Decimal("0"))


def _fmt(value: Decimal) -> str:
    """Miqdorni odam o'qiy oladigan ko'rinishda: 5.000 → 5, 1.500 → 1.5."""
    v = (value or Decimal("0")).normalize()
    # normalize() 5 ni 5E+0 ga aylantirishi mumkin — buni to'g'rilaymiz.
    return format(v, "f")

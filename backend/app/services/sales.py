"""
Sotuv xizmati: chek yaratish, bekor qilish, nasiya to'lovi.

Bu yerdagi asosiy tamoyil — SUMMALARNI SERVER HISOBLAYDI. Kassadan
kelgan `total` ga umuman qaralmaydi: brauzerdagi hisob-kitobga ishonish
narxni o'zgartirib yuborish uchun ochiq eshik bo'lardi. Kassa nima
yuborishidan qat'i nazar, bazaga serverning hisobi tushadi.
"""

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.permissions import has_permission
from app.models.catalog import Product
from app.models.partner import Customer
from app.models.sale import DebtPayment, HeldCart, Sale, SaleItem
from app.models.store import Store
from app.models.user import User
from app.schemas.sale import SaleCreate
from app.services import numbering, stock as stock_service

MONEY = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    """
    Pul qiymatini ikki xonagacha yaxlitlaydi.

    ROUND_HALF_UP — odam kutgan yaxlitlash (0.5 → 1). Python'dagi
    standart ROUND_HALF_EVEN (0.5 → 0, 1.5 → 2) buxgalteriya uchun
    to'g'ri, lekin kassada "nega 12.5 so'm 12 bo'ldi?" degan savol
    tug'diradi.
    """
    return (value or Decimal("0")).quantize(MONEY, rounding=ROUND_HALF_UP)


async def find_existing_by_tx(
    db: AsyncSession, store_id: int, client_tx_id: Optional[str]
) -> Optional[Sale]:
    """
    Shu savat allaqachon sotilganmi.

    Tarmoq uzilganda kassa javobni ololmaydi va so'rovni qayta yuboradi.
    Bunday holatda ikkinchi chek yaratilmasligi, birinchisi qaytarilishi
    kerak — aks holda bitta savdo ikki marta yozilardi.
    """
    if not client_tx_id:
        return None
    result = await db.execute(
        select(Sale)
        .options(selectinload(Sale.items))
        .where(Sale.store_id == store_id, Sale.client_tx_id == client_tx_id)
    )
    return result.scalars().first()


async def create_sale(
    db: AsyncSession,
    *,
    store: Store,
    user: User,
    payload: SaleCreate,
) -> Sale:
    """
    Yangi chek.

    Bosqichlar: tovarlarni qulflash → qoldiq va narxni tekshirish →
    summalarni hisoblash → to'lovni tekshirish → yozib qo'yish.
    Hammasi bitta tranzaksiyada: yarim yozilgan chek (qoldiq kamaygan,
    lekin chek yo'q) bo'lishi mumkin emas.
    """
    # Takroriy so'rov — birinchi natijani qaytaramiz.
    existing = await find_existing_by_tx(db, store.id, payload.client_tx_id)
    if existing:
        return existing

    if not has_permission(user, "can_sell"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Sotish huquqingiz yo'q"
        )
    if payload.payment_type == "debt" and not has_permission(user, "can_sell_debt"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Nasiyaga sotish huquqingiz yo'q",
        )

    # Bir savatda bir tovar ikki marta bo'lishi mumkin (kassir ikki
    # marta skanerladi) — miqdorlarni birlashtiramiz, aks holda qoldiq
    # tekshiruvi har bir satr uchun alohida o'tib ketardi.
    merged: dict[int, list] = {}
    for line in payload.items:
        key = line.product_id
        if key in merged:
            merged[key][0] += line.qty
            merged[key][1] += line.discount
        else:
            # [qty, discount, price]
            merged[key] = [line.qty, line.discount, line.price]

    products = await stock_service.lock_products(db, store.id, merged.keys())
    allow_negative = stock_service.may_go_negative(store, user)
    can_change_price = has_permission(user, "can_change_price")

    items: list[SaleItem] = []
    subtotal = Decimal("0")
    line_discounts = Decimal("0")
    cost_total = Decimal("0")

    for product_id, (qty, discount, custom_price) in merged.items():
        product = products[product_id]

        if not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"«{product.name}» sotuvdan olingan",
            )

        stock_service.check_fractional(product, qty)
        stock_service.check_availability(product, qty, allow_negative=allow_negative)

        # Katalog narxi — miqdorga qarab ulgurji bo'lishi mumkin.
        catalog_price = product.price_for_qty(qty)

        price = catalog_price
        if custom_price is not None and custom_price != catalog_price:
            if not can_change_price:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        f"«{product.name}» narxini o'zgartirish huquqingiz yo'q"
                    ),
                )
            price = money(custom_price)

        gross = money(price * qty)
        discount = money(discount)
        if discount > gross:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"«{product.name}» uchun chegirma satr summasidan katta",
            )
        line_total = money(gross - discount)

        # Tannarx SOTUV PAYTIDA qotiriladi: keyin yangi kirim kelib
        # tannarx o'zgarsa, o'tgan oyning foydasi o'zgarib ketmasligi kerak.
        line_cost = money((product.cost_price or Decimal("0")) * qty)

        items.append(
            SaleItem(
                product_id=product.id,
                product_name=product.name,
                barcode=product.barcode,
                unit=product.unit,
                qty=qty,
                catalog_price=catalog_price,
                price=price,
                discount=discount,
                total=line_total,
                cost_price=product.cost_price or Decimal("0"),
            )
        )

        subtotal += gross
        line_discounts += discount
        cost_total += line_cost

        stock_service.apply_delta(product, -qty)

    subtotal = money(subtotal)

    # Chekka beriladigan chegirma — summa yoki foiz.
    cart_discount = money(payload.discount)
    if payload.discount_percent > 0:
        cart_discount = money(
            (subtotal - line_discounts) * payload.discount_percent / Decimal("100")
        )

    discount_total = money(line_discounts + cart_discount)
    total = money(subtotal - discount_total)

    if total < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Chegirma chek summasidan katta",
        )

    # --- To'lov ---
    paid_cash = money(payload.paid_cash)
    paid_card = money(payload.paid_card)
    paid_transfer = money(payload.paid_transfer)

    if payload.payment_type == "cash" and paid_cash == 0:
        # Oddiy naqd to'lovda kassa summani alohida yubormasligi mumkin.
        paid_cash = total
    elif payload.payment_type == "card" and paid_card == 0:
        paid_card = total
    elif payload.payment_type == "transfer" and paid_transfer == 0:
        paid_transfer = total

    paid_total = money(paid_cash + paid_card + paid_transfer)
    debt_amount = money(total - paid_total)

    if debt_amount < 0:
        # Naqd to'lovda ortiqchasi qaytim, boshqasida — xato.
        if payload.payment_type in ("cash", "mixed"):
            debt_amount = Decimal("0")
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="To'langan summa chek summasidan ko'p",
            )

    if debt_amount > 0:
        if not has_permission(user, "can_sell_debt"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Qarz qoldirish huquqingiz yo'q",
            )
        if payload.customer_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Qarz qoladigan chek uchun mijoz tanlanishi shart",
            )

    customer = await _resolve_customer(db, store.id, payload.customer_id)
    if customer and debt_amount > 0:
        _check_credit_limit(customer, debt_amount)

    # Qaytim: kassirga berilgan naqd minus chek summasi.
    cash_received = money(payload.cash_received)
    change_given = Decimal("0")
    if cash_received > 0:
        if cash_received < paid_cash:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Olingan naqd pul to'lov summasidan kam",
            )
        change_given = money(cash_received - paid_cash)

    receipt_no = await numbering.next_receipt_no(db, store.id)
    cost_total = money(cost_total)

    sale = Sale(
        store_id=store.id,
        receipt_no=receipt_no,
        client_tx_id=payload.client_tx_id,
        seller_id=user.id,
        customer_id=customer.id if customer else None,
        subtotal=subtotal,
        discount_total=discount_total,
        total=total,
        payment_type=payload.payment_type,
        paid_cash=paid_cash,
        paid_card=paid_card,
        paid_transfer=paid_transfer,
        cash_received=cash_received,
        change_given=change_given,
        debt_amount=debt_amount,
        debt_remaining=debt_amount,
        debt_due_date=payload.debt_due_date,
        cost_total=cost_total,
        profit_total=money(total - cost_total),
        note=payload.note,
        items=items,
    )
    db.add(sale)

    if customer and debt_amount > 0:
        customer.debt_total = money(customer.debt_total + debt_amount)

    # Kutib turgan savatdan sotildi — endi u kerak emas.
    if payload.held_cart_id:
        held = await db.get(HeldCart, payload.held_cart_id)
        if held and held.store_id == store.id:
            await db.delete(held)

    await db.flush()
    return sale


async def cancel_sale(
    db: AsyncSession, *, sale: Sale, user: User, reason: str
) -> Sale:
    """
    Chekni bekor qilish.

    Chek O'CHIRILMAYDI: raqamlar uzluksiz qolishi kerak. Qoldiqlar
    qaytariladi, qarz bekor qilinadi, hisobotlarda chek `is_canceled`
    bo'yicha chetlab o'tiladi.
    """
    if sale.is_canceled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Chek allaqachon bekor qilingan"
        )

    # Qisman qaytarilgan chekni bekor qilib bo'lmaydi: qoldiqni qancha
    # qaytarish kerakligi noaniq bo'lib qoladi (qaytarish hujjati ham
    # o'sha tovarni qaytargan). Avval qaytarish hujjati bekor qilinsin.
    if any(item.returned_qty > 0 for item in sale.items):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Bu chek bo'yicha qaytarish rasmiylashtirilgan. "
                "Avval qaytarish hujjatini bekor qiling."
            ),
        )

    product_ids = [i.product_id for i in sale.items if i.product_id]
    products = await stock_service.lock_products(db, sale.store_id, product_ids)

    for item in sale.items:
        product = products.get(item.product_id) if item.product_id else None
        if product:
            stock_service.apply_delta(product, item.qty)

    # Qarzni bekor qilamiz — to'langan qismi bo'lsa ham, chek yo'q.
    if sale.customer_id and sale.debt_remaining > 0:
        customer = await db.get(Customer, sale.customer_id)
        if customer:
            customer.debt_total = money(
                max(Decimal("0"), customer.debt_total - sale.debt_remaining)
            )

    sale.is_canceled = True
    sale.canceled_at = datetime.now(timezone.utc)
    sale.canceled_by_id = user.id
    sale.cancel_reason = reason
    sale.debt_remaining = Decimal("0")

    await db.flush()
    return sale


async def pay_debt(
    db: AsyncSession,
    *,
    store_id: int,
    sale: Sale,
    user: User,
    amount: Decimal,
    payment_type: str = "cash",
    note: Optional[str] = None,
) -> DebtPayment:
    """Nasiyaga to'lov qabul qilish."""
    amount = money(amount)

    if sale.is_canceled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bekor qilingan chek bo'yicha to'lov qabul qilinmaydi",
        )
    if sale.debt_remaining <= 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Bu chekda qarz qolmagan"
        )
    if amount > sale.debt_remaining:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"To'lov qarzdan ko'p: qarz {sale.debt_remaining}, "
                f"to'lov {amount}"
            ),
        )

    payment = DebtPayment(
        store_id=store_id,
        sale_id=sale.id,
        customer_id=sale.customer_id,
        received_by_id=user.id,
        amount=amount,
        payment_type=payment_type,
        note=note,
    )
    db.add(payment)

    sale.debt_remaining = money(sale.debt_remaining - amount)

    # Chekdagi to'lov ustunlari ham o'sadi: "bu chek bo'yicha jami
    # qancha naqd tushdi" degan savol hisobotda shu ustunlardan
    # javob oladi.
    if payment_type == "cash":
        sale.paid_cash = money(sale.paid_cash + amount)
    elif payment_type == "card":
        sale.paid_card = money(sale.paid_card + amount)
    else:
        sale.paid_transfer = money(sale.paid_transfer + amount)

    if sale.customer_id:
        customer = await db.get(Customer, sale.customer_id)
        if customer:
            customer.debt_total = money(
                max(Decimal("0"), customer.debt_total - amount)
            )

    await db.flush()
    return payment


async def _resolve_customer(
    db: AsyncSession, store_id: int, customer_id: Optional[int]
) -> Optional[Customer]:
    if customer_id is None:
        return None
    customer = await db.get(Customer, customer_id)
    if not customer or customer.store_id != store_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Mijoz topilmadi"
        )
    return customer


def _check_credit_limit(customer: Customer, new_debt: Decimal) -> None:
    """
    Nasiya chegarasi.

    Nol — cheklanmagan degani. Chegara belgilangan bo'lsa, yangi qarz
    bilan birga jami qarz undan oshib ketmasligi kerak.
    """
    if customer.credit_limit <= 0:
        return
    projected = customer.debt_total + new_debt
    if projected > customer.credit_limit:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"«{customer.name}» uchun nasiya chegarasi oshib ketadi: "
                f"chegara {customer.credit_limit}, qarz {projected} bo'lar edi"
            ),
        )

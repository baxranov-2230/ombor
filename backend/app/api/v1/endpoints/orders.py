"""Onlayn do'kon: buyurtmalar, bannerlar va ochiq (xaridor) API."""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.db.session import get_db
from app.models.catalog import Product
from app.models.partner import Customer
from app.models.sale import Sale, SaleItem
from app.models.shop import Banner, Notification, Order, OrderItem
from app.models.store import Store
from app.schemas.common import Message, Page
from app.schemas.shop import (
    BannerCreate,
    BannerOut,
    BannerUpdate,
    OrderItemOut,
    OrderOut,
    OrderPublicCreate,
    OrderStatusUpdate,
)
from app.services import numbering, stock as stock_service
from app.services.sales import money

router = APIRouter()


def _to_out(order: Order) -> OrderOut:
    return OrderOut(
        id=order.id,
        order_no=order.order_no,
        created_at=order.created_at,
        customer_id=order.customer_id,
        customer_name=order.customer_name or (order.customer.name if order.customer else None),
        customer_phone=order.customer_phone,
        delivery_address=order.delivery_address,
        delivery_lat=order.delivery_lat,
        delivery_lon=order.delivery_lon,
        comment=order.comment,
        subtotal=order.subtotal,
        delivery_fee=order.delivery_fee,
        total=order.total,
        status=order.status,
        accepted_at=order.accepted_at,
        completed_at=order.completed_at,
        canceled_at=order.canceled_at,
        cancel_reason=order.cancel_reason,
        sale_id=order.sale_id,
        items=[OrderItemOut.model_validate(i) for i in order.items],
    )


# ══════════════════════════ Do'kon tomoni ══════════════════════════
@router.get("", response_model=Page[OrderOut])
async def list_orders(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_online_shop")),
    order_status: Optional[str] = Query(default=None, alias="status"),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    stmt = (
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.customer))
        .where(Order.store_id == store.id)
    )
    if order_status:
        stmt = stmt.where(Order.status == order_status)
    if date_from:
        stmt = stmt.where(Order.created_at >= _day_start(date_from))
    if date_to:
        stmt = stmt.where(Order.created_at <= _day_end(date_to))

    # Yangi buyurtmalar tepada: ular javob kutayapti.
    stmt = stmt.order_by(
        (Order.status == "new").desc(), Order.created_at.desc()
    )

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    orders = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size)))
        .scalars()
        .unique()
        .all()
    )
    return Page[OrderOut](
        items=[_to_out(o) for o in orders],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.get("/{order_id}", response_model=OrderOut)
async def get_order(
    order_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_online_shop")),
):
    return _to_out(await _get_owned(db, store.id, order_id))


@router.patch("/{order_id}/status", response_model=OrderOut)
async def update_status(
    order_id: int,
    payload: OrderStatusUpdate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_online_shop")),
):
    """
    Buyurtma holatini o'zgartirish.

    «Yetkazildi» ga o'tishda CHEK yaratiladi va aynan o'shanda qoldiq
    kamayadi. Shu paytgacha tovar zaxiraga olinmagan: buyurtma bekor
    qilinishi mumkin, va har bir bekor qilish qoldiqni qaytarish
    amalini talab qilardi.
    """
    order = await _get_owned(db, store.id, order_id)

    if order.status == payload.status:
        return _to_out(order)
    if order.status in ("delivered", "canceled"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Yakunlangan buyurtmaning holatini o'zgartirib bo'lmaydi",
        )

    now = datetime.now(timezone.utc)
    order.handled_by_id = user.id

    if payload.status == "accepted":
        order.accepted_at = now
    elif payload.status == "canceled":
        order.canceled_at = now
        order.cancel_reason = payload.cancel_reason
    elif payload.status == "delivered":
        await _complete_order(db, store=store, order=order, user=user)
        order.completed_at = now

    order.status = payload.status
    await db.commit()

    order = await _get_owned(db, store.id, order_id)
    return _to_out(order)


async def _complete_order(db: AsyncSession, *, store: Store, order: Order, user) -> None:
    """Buyurtmadan chek yaratadi va qoldiqni kamaytiradi."""
    product_ids = [i.product_id for i in order.items if i.product_id]
    products = await stock_service.lock_products(db, store.id, product_ids)
    allow_negative = stock_service.may_go_negative(store, user)

    items: list[SaleItem] = []
    subtotal = Decimal("0")
    cost_total = Decimal("0")

    for item in order.items:
        product = products.get(item.product_id) if item.product_id else None
        if not product:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"«{item.product_name}» katalogdan o'chirilgan",
            )

        stock_service.check_availability(
            product, item.qty, allow_negative=allow_negative
        )

        cost = product.cost_price or Decimal("0")
        items.append(
            SaleItem(
                product_id=product.id,
                product_name=product.name,
                barcode=product.barcode,
                unit=product.unit,
                qty=item.qty,
                catalog_price=product.sale_price,
                price=item.price,
                discount=Decimal("0"),
                total=item.total,
                cost_price=cost,
            )
        )
        subtotal += item.total
        cost_total += money(cost * item.qty)
        stock_service.apply_delta(product, -item.qty)

    # Yetkazib berish haqi chek summasiga kiradi, lekin tovar satri
    # emas: uning tannarxi yo'q va u foyda hisobiga tushmasligi kerak.
    total = money(subtotal + order.delivery_fee)
    cost_total = money(cost_total)

    sale = Sale(
        store_id=store.id,
        receipt_no=await numbering.next_receipt_no(db, store.id),
        seller_id=user.id,
        customer_id=order.customer_id,
        order_id=order.id,
        subtotal=money(subtotal),
        discount_total=Decimal("0"),
        total=total,
        payment_type="cash",
        paid_cash=total,
        cost_total=cost_total,
        profit_total=money(total - cost_total - order.delivery_fee),
        note=f"Onlayn buyurtma №{order.order_no}",
        items=items,
    )
    db.add(sale)
    await db.flush()

    order.sale_id = sale.id


# --- Bannerlar ----------------------------------------------------------------
@router.get("/banners/list", response_model=list[BannerOut])
async def list_banners(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_online_shop")),
):
    result = await db.execute(
        select(Banner)
        .where(Banner.store_id == store.id)
        .order_by(Banner.sort_order, Banner.id)
    )
    return [BannerOut.model_validate(b) for b in result.scalars().all()]


@router.post("/banners", response_model=BannerOut, status_code=status.HTTP_201_CREATED)
async def create_banner(
    payload: BannerCreate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_online_shop")),
):
    banner = Banner(store_id=store.id, **payload.model_dump())
    db.add(banner)
    await db.commit()
    await db.refresh(banner)
    return BannerOut.model_validate(banner)


@router.patch("/banners/{banner_id}", response_model=BannerOut)
async def update_banner(
    banner_id: int,
    payload: BannerUpdate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_online_shop")),
):
    banner = await db.get(Banner, banner_id)
    if not banner or banner.store_id != store.id:
        raise HTTPException(status_code=404, detail="Banner topilmadi")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(banner, field, value)
    await db.commit()
    await db.refresh(banner)
    return BannerOut.model_validate(banner)


@router.delete("/banners/{banner_id}", response_model=Message)
async def delete_banner(
    banner_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_online_shop")),
):
    banner = await db.get(Banner, banner_id)
    if not banner or banner.store_id != store.id:
        raise HTTPException(status_code=404, detail="Banner topilmadi")
    await db.delete(banner)
    await db.commit()
    return Message(detail="Banner o'chirildi")


# ══════════════════ Ochiq API (xaridor uchun, tokensiz) ══════════════════
public_router = APIRouter()


@public_router.get("/{slug}", response_model=dict)
async def shop_page(slug: str, db: AsyncSession = Depends(get_db)):
    """
    Onlayn do'kon sahifasi: ma'lumot, bannerlar, tovarlar.

    Autentifikatsiyasiz. Faqat `shop_visible` tovarlar va faqat ochiq
    ma'lumot qaytadi — tannarx, qoldiq soni va ichki maydonlar YO'Q.
    """
    store = (
        await db.execute(
            select(Store).where(
                Store.shop_slug == slug,
                Store.shop_enabled.is_(True),
                Store.is_active.is_(True),
            )
        )
    ).scalars().first()

    if not store:
        raise HTTPException(status_code=404, detail="Do'kon topilmadi")

    products = (
        await db.execute(
            select(Product)
            .where(
                Product.store_id == store.id,
                Product.is_active.is_(True),
                Product.shop_visible.is_(True),
            )
            .order_by(Product.shop_discount_percent.desc(), Product.name)
        )
    ).scalars().all()

    banners = (
        await db.execute(
            select(Banner)
            .where(Banner.store_id == store.id, Banner.is_active.is_(True))
            .order_by(Banner.sort_order, Banner.id)
        )
    ).scalars().all()

    return {
        "store": {
            "name": store.name,
            "phone": store.phone,
            "address": store.address,
            "about": store.shop_about,
            "lat": str(store.shop_lat) if store.shop_lat else None,
            "lon": str(store.shop_lon) if store.shop_lon else None,
            "currency": store.currency,
            "delivery_fee": str(store.shop_delivery_fee),
            "min_order": str(store.shop_min_order),
            "logo": store.logo_path,
        },
        "banners": [
            {"id": b.id, "title": b.title, "image": b.image_path,
             "link": b.link_url, "product_id": b.product_id}
            for b in banners
        ],
        "products": [
            {
                "id": p.id,
                "name": p.name,
                "price": str(p.sale_price),
                "discount_percent": str(p.shop_discount_percent),
                "unit": p.unit,
                "image": p.image_path,
                "category_id": p.category_id,
                # Aniq son emas, faqat bor-yo'qligi: raqobatchi do'kon
                # qoldig'ini bilishi shart emas.
                "in_stock": bool(p.stock > 0),
            }
            for p in products
        ],
    }


@public_router.post("/{slug}/orders", response_model=dict, status_code=201)
async def create_public_order(
    slug: str,
    payload: OrderPublicCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Xaridor buyurtma yuboradi.

    Narxlar SERVERDAGI katalogdan olinadi — mijozdan kelgan narxga
    ishonilmaydi. Qoldiq zaxiraga olinmaydi: buyurtma tasdiqlanmagan
    va do'kon uni rad etishi mumkin.
    """
    store = (
        await db.execute(
            select(Store).where(
                Store.shop_slug == slug,
                Store.shop_enabled.is_(True),
                Store.is_active.is_(True),
            )
        )
    ).scalars().first()
    if not store:
        raise HTTPException(status_code=404, detail="Do'kon topilmadi")

    ids = [line.product_id for line in payload.items]
    rows = (
        await db.execute(
            select(Product).where(
                Product.store_id == store.id,
                Product.id.in_(ids),
                Product.shop_visible.is_(True),
                Product.is_active.is_(True),
            )
        )
    ).scalars().all()
    products = {p.id: p for p in rows}

    missing = [i for i in ids if i not in products]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ba'zi tovarlar endi mavjud emas. Savatni yangilang.",
        )

    items: list[OrderItem] = []
    subtotal = Decimal("0")

    for line in payload.items:
        product = products[line.product_id]
        price = product.sale_price
        if product.shop_discount_percent > 0:
            price = money(
                price * (Decimal("100") - product.shop_discount_percent) / Decimal("100")
            )
        line_total = money(price * line.qty)
        items.append(
            OrderItem(
                product_id=product.id,
                product_name=product.name,
                qty=line.qty,
                price=price,
                total=line_total,
            )
        )
        subtotal += line_total

    subtotal = money(subtotal)
    if store.shop_min_order > 0 and subtotal < store.shop_min_order:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Eng kam buyurtma summasi: {store.shop_min_order}",
        )

    order = Order(
        store_id=store.id,
        order_no=await numbering.next_doc_no(db, store.id, "order"),
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        delivery_address=payload.delivery_address,
        delivery_lat=payload.delivery_lat,
        delivery_lon=payload.delivery_lon,
        comment=payload.comment,
        subtotal=subtotal,
        delivery_fee=store.shop_delivery_fee,
        total=money(subtotal + store.shop_delivery_fee),
        status="new",
        items=items,
    )
    db.add(order)

    # Mijoz kartochkasini telefon bo'yicha topamiz — takroriy xaridor
    # tarixi bir joyda to'plansin.
    customer = (
        await db.execute(
            select(Customer).where(
                Customer.store_id == store.id,
                Customer.phone == payload.customer_phone,
            )
        )
    ).scalars().first()
    if customer:
        order.customer_id = customer.id

    db.add(
        Notification(
            store_id=store.id,
            kind="order",
            title="Yangi onlayn buyurtma",
            body=f"{payload.customer_name} · {order.total} {store.currency}",
            link=f"orders/{order.id}",
        )
    )

    await db.commit()
    await db.refresh(order)

    return {
        "order_id": order.id,
        "order_no": order.order_no,
        "total": str(order.total),
        "status": order.status,
        "detail": "Buyurtmangiz qabul qilindi. Tez orada bog'lanamiz.",
    }


# --- Yordamchilar -------------------------------------------------------------
async def _get_owned(db: AsyncSession, store_id: int, order_id: int) -> Order:
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.customer))
        .where(Order.id == order_id, Order.store_id == store_id)
    )
    order = result.scalars().first()
    if not order:
        raise HTTPException(status_code=404, detail="Buyurtma topilmadi")
    return order


def _day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def _day_end(d: date) -> datetime:
    return datetime.combine(d, time.max, tzinfo=timezone.utc)

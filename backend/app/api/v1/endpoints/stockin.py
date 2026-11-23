"""Kirim hujjatlari."""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.db.session import get_db
from app.models.partner import Supplier
from app.models.stock import StockIn, StockInItem
from app.schemas.common import Message, Page
from app.schemas.stock import (
    DocCancel,
    StockInBrief,
    StockInCreate,
    StockInItemOut,
    StockInOut,
)
from app.services import numbering, stock as stock_service
from app.services.sales import money

router = APIRouter()


def _to_out(doc: StockIn) -> StockInOut:
    return StockInOut(
        id=doc.id,
        doc_no=doc.doc_no,
        invoice_no=doc.invoice_no,
        doc_date=doc.doc_date,
        created_at=doc.created_at,
        supplier_id=doc.supplier_id,
        supplier_name=doc.supplier.name if doc.supplier else None,
        created_by_name=doc.created_by.full_name if doc.created_by else None,
        total=doc.total,
        paid_amount=doc.paid_amount,
        debt_remaining=doc.debt_remaining,
        due_date=doc.due_date,
        note=doc.note,
        is_canceled=doc.is_canceled,
        items=[StockInItemOut.model_validate(i) for i in doc.items],
    )


@router.get("", response_model=Page[StockInBrief])
async def list_stock_ins(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
    supplier_id: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    only_unpaid: bool = False,
    include_canceled: bool = False,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    """Kirim hujjatlari ro'yxati."""
    stmt = (
        select(StockIn)
        .options(selectinload(StockIn.supplier))
        .where(StockIn.store_id == store.id)
    )
    if not include_canceled:
        stmt = stmt.where(StockIn.is_canceled.is_(False))
    if supplier_id:
        stmt = stmt.where(StockIn.supplier_id == supplier_id)
    if date_from:
        stmt = stmt.where(StockIn.created_at >= _day_start(date_from))
    if date_to:
        stmt = stmt.where(StockIn.created_at <= _day_end(date_to))
    if only_unpaid:
        stmt = stmt.where(StockIn.debt_remaining > 0)

    stmt = stmt.order_by(StockIn.created_at.desc())

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    docs = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size)))
        .scalars()
        .unique()
        .all()
    )

    counts = {}
    if docs:
        rows = await db.execute(
            select(StockInItem.stock_in_id, func.count())
            .where(StockInItem.stock_in_id.in_([d.id for d in docs]))
            .group_by(StockInItem.stock_in_id)
        )
        counts = {k: int(v) for k, v in rows.all()}

    return Page[StockInBrief](
        items=[
            StockInBrief(
                id=d.id,
                doc_no=d.doc_no,
                created_at=d.created_at,
                supplier_name=d.supplier.name if d.supplier else None,
                total=d.total,
                debt_remaining=d.debt_remaining,
                item_count=counts.get(d.id, 0),
                is_canceled=d.is_canceled,
            )
            for d in docs
        ],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.get("/{doc_id}", response_model=StockInOut)
async def get_stock_in(
    doc_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    return _to_out(await _get_owned(db, store.id, doc_id))


@router.post("", response_model=StockInOut, status_code=status.HTTP_201_CREATED)
async def create_stock_in(
    payload: StockInCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    """
    Tovar kirimi.

    Uchta ish bir vaqtda bajariladi: qoldiq oshadi, tannarx qayta
    hisoblanadi (o'rtacha tortilgan), to'lanmagan qism yetkazib beruvchiga
    qarz bo'lib yoziladi.
    """
    supplier = await _resolve_supplier(db, store.id, payload.supplier_id)

    # Bir hujjatda bir tovar ikki satrda bo'lishi mumkin — birlashtiramiz,
    # aks holda tannarxni ikki marta qayta hisoblardik va o'rtacha qiymat
    # buzilardi.
    merged: dict[int, dict] = {}
    for line in payload.items:
        entry = merged.setdefault(
            line.product_id,
            {"qty": Decimal("0"), "cost": line.cost_price,
             "sale": line.new_sale_price, "expires": line.expires_at},
        )
        entry["qty"] += line.qty
        # Oxirgi satrdagi narx ustun: kassir odatda tuzatish uchun
        # qayta kiritadi.
        entry["cost"] = line.cost_price
        if line.new_sale_price is not None:
            entry["sale"] = line.new_sale_price

    products = await stock_service.lock_products(db, store.id, merged.keys())

    items: list[StockInItem] = []
    total = Decimal("0")

    for product_id, entry in merged.items():
        product = products[product_id]
        qty, cost = entry["qty"], entry["cost"]

        stock_service.check_fractional(product, qty)

        line_total = money(cost * qty)
        items.append(
            StockInItem(
                product_id=product.id,
                product_name=product.name,
                qty=qty,
                cost_price=cost,
                new_sale_price=entry["sale"],
                total=line_total,
                expires_at=entry["expires"],
            )
        )
        total += line_total

        # Tartib muhim: tannarx ESKI qoldiq bo'yicha hisoblanadi,
        # shuning uchun avval yangilanadi, keyin qoldiq oshadi.
        stock_service.update_cost_price(product, cost, qty)
        stock_service.apply_delta(product, qty)

        if entry["sale"] is not None:
            product.sale_price = entry["sale"]

    total = money(total)
    paid = money(payload.paid_amount)
    if paid > total:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="To'langan summa hujjat summasidan ko'p",
        )
    debt = money(total - paid)

    doc = StockIn(
        store_id=store.id,
        supplier_id=supplier.id if supplier else None,
        created_by_id=user.id,
        doc_no=await numbering.next_doc_no(db, store.id, "stock_in"),
        invoice_no=payload.invoice_no,
        doc_date=payload.doc_date,
        total=total,
        paid_amount=paid,
        debt_remaining=debt,
        due_date=payload.due_date,
        note=payload.note,
        items=items,
    )
    db.add(doc)

    if supplier and debt > 0:
        supplier.debt_total = money(supplier.debt_total + debt)

    await db.commit()

    doc = await _get_owned(db, store.id, doc.id)
    return _to_out(doc)


@router.post("/{doc_id}/cancel", response_model=StockInOut)
async def cancel_stock_in(
    doc_id: int,
    payload: DocCancel,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    """
    Kirimni bekor qilish.

    Qoldiq teskarisiga qaytariladi. Tannarx TIKLANMAYDI: o'rtacha
    tortilgan qiymatni orqaga hisoblab bo'lmaydi (oradan boshqa
    kirimlar o'tgan bo'lishi mumkin). Bu ataylab qabul qilingan
    cheklov — aniq qiymat kerak bo'lsa, tovar kartochkasida qo'lda
    tuzatiladi.
    """
    doc = await _get_owned(db, store.id, doc_id)

    if doc.is_canceled:
        raise HTTPException(status_code=409, detail="Hujjat allaqachon bekor qilingan")
    if any(i.returned_qty > 0 for i in doc.items):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu kirim bo'yicha qaytarish bor. Avval qaytarishni bekor qiling.",
        )
    if doc.paid_amount > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Hujjat bo'yicha to'lov qilingan. Avval to'lovni bekor qiling."
            ),
        )

    products = await stock_service.lock_products(
        db, store.id, [i.product_id for i in doc.items if i.product_id]
    )
    for item in doc.items:
        product = products.get(item.product_id) if item.product_id else None
        if product:
            stock_service.apply_delta(product, -item.qty)

    if doc.supplier_id and doc.debt_remaining > 0:
        supplier = await db.get(Supplier, doc.supplier_id)
        if supplier:
            supplier.debt_total = money(
                max(Decimal("0"), supplier.debt_total - doc.debt_remaining)
            )

    doc.is_canceled = True
    doc.canceled_at = datetime.now(timezone.utc)
    doc.debt_remaining = Decimal("0")
    if payload.reason:
        doc.note = f"{doc.note or ''}\nBekor qilindi: {payload.reason}".strip()

    await db.commit()
    doc = await _get_owned(db, store.id, doc_id)
    return _to_out(doc)


# --- Yordamchilar -------------------------------------------------------------
async def _get_owned(db: AsyncSession, store_id: int, doc_id: int) -> StockIn:
    result = await db.execute(
        select(StockIn)
        .options(
            selectinload(StockIn.items),
            selectinload(StockIn.supplier),
            selectinload(StockIn.created_by),
        )
        .where(StockIn.id == doc_id, StockIn.store_id == store_id)
    )
    doc = result.scalars().first()
    if not doc:
        raise HTTPException(status_code=404, detail="Kirim hujjati topilmadi")
    return doc


async def _resolve_supplier(
    db: AsyncSession, store_id: int, supplier_id: Optional[int]
) -> Optional[Supplier]:
    if supplier_id is None:
        return None
    supplier = await db.get(Supplier, supplier_id)
    if not supplier or supplier.store_id != store_id:
        raise HTTPException(status_code=404, detail="Yetkazib beruvchi topilmadi")
    return supplier


def _day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def _day_end(d: date) -> datetime:
    return datetime.combine(d, time.max, tzinfo=timezone.utc)

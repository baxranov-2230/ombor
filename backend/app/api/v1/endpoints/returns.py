"""Qaytarishlar: xaridordan va yetkazib beruvchiga."""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.db.session import get_db
from app.models.partner import Customer, Supplier
from app.models.returns import (
    SaleReturn,
    SaleReturnItem,
    SupplierReturn,
    SupplierReturnItem,
)
from app.models.sale import Sale, SaleItem
from app.models.stock import StockIn, StockInItem
from app.schemas.common import Page
from app.schemas.returns import (
    SaleReturnCreate,
    SaleReturnItemOut,
    SaleReturnOut,
    SupplierReturnCreate,
    SupplierReturnItemOut,
    SupplierReturnOut,
)
from app.schemas.stock import DocCancel
from app.services import numbering, stock as stock_service
from app.services.sales import money

router = APIRouter()


# ══════════════════════ Xaridordan qaytarish ══════════════════════
def _sale_return_out(doc: SaleReturn, receipt_no: Optional[int] = None) -> SaleReturnOut:
    return SaleReturnOut(
        id=doc.id,
        doc_no=doc.doc_no,
        created_at=doc.created_at,
        sale_id=doc.sale_id,
        sale_receipt_no=receipt_no,
        customer_id=doc.customer_id,
        customer_name=doc.customer.name if doc.customer else None,
        created_by_name=doc.created_by.full_name if doc.created_by else None,
        total=doc.total,
        refund_type=doc.refund_type,
        restock=doc.restock,
        reason=doc.reason,
        note=doc.note,
        is_canceled=doc.is_canceled,
        items=[SaleReturnItemOut.model_validate(i) for i in doc.items],
    )


@router.get("/sales", response_model=Page[SaleReturnOut])
async def list_sale_returns(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_returns")),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    include_canceled: bool = False,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    stmt = (
        select(SaleReturn)
        .options(
            selectinload(SaleReturn.items),
            selectinload(SaleReturn.customer),
            selectinload(SaleReturn.created_by),
        )
        .where(SaleReturn.store_id == store.id)
    )
    if not include_canceled:
        stmt = stmt.where(SaleReturn.is_canceled.is_(False))
    if date_from:
        stmt = stmt.where(SaleReturn.created_at >= _day_start(date_from))
    if date_to:
        stmt = stmt.where(SaleReturn.created_at <= _day_end(date_to))

    stmt = stmt.order_by(SaleReturn.created_at.desc())
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    docs = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size)))
        .scalars()
        .unique()
        .all()
    )

    # Chek raqamlari — bitta qo'shimcha so'rovda.
    sale_ids = {d.sale_id for d in docs if d.sale_id}
    receipts = {}
    if sale_ids:
        rows = await db.execute(
            select(Sale.id, Sale.receipt_no).where(Sale.id.in_(sale_ids))
        )
        receipts = {r[0]: r[1] for r in rows.all()}

    return Page[SaleReturnOut](
        items=[_sale_return_out(d, receipts.get(d.sale_id)) for d in docs],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.post("/sales", response_model=SaleReturnOut, status_code=status.HTTP_201_CREATED)
async def create_sale_return(
    payload: SaleReturnCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_returns")),
):
    """
    Xaridordan tovar qabul qilish.

    Chek ko'rsatilsa — narx sotilgan narxda olinadi va bir tovarni ikki
    marta qaytarib olishning oldi olinadi (`SaleItem.returned_qty`).
    Cheksiz ham mumkin: xaridor chekni yo'qotgan bo'lsa, joriy narxda.
    """
    sale: Optional[Sale] = None
    if payload.sale_id:
        sale = await _get_sale(db, store.id, payload.sale_id)
        if sale.is_canceled:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bekor qilingan chek bo'yicha qaytarish rasmiylashtirilmaydi",
            )

    sale_items = {i.id: i for i in sale.items} if sale else {}

    products = await stock_service.lock_products(
        db, store.id, [line.product_id for line in payload.items]
    )

    items: list[SaleReturnItem] = []
    total = Decimal("0")

    for line in payload.items:
        product = products[line.product_id]

        if line.sale_item_id is not None:
            sale_item = sale_items.get(line.sale_item_id)
            if sale_item is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Chek satri topilmadi",
                )
            if line.qty > sale_item.returnable_qty:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"«{sale_item.product_name}»: qaytarish mumkin bo'lgan "
                        f"miqdor {sale_item.returnable_qty}, so'ralgan {line.qty}"
                    ),
                )
            price = sale_item.price
            cost = sale_item.cost_price
            sale_item.returned_qty += line.qty
        else:
            # Cheksiz qaytarish — narx ko'rsatilmasa katalogdagi joriy narx.
            price = line.price if line.price is not None else product.sale_price
            cost = product.cost_price or Decimal("0")

        line_total = money(price * line.qty)
        items.append(
            SaleReturnItem(
                product_id=product.id,
                sale_item_id=line.sale_item_id,
                product_name=product.name,
                qty=line.qty,
                price=price,
                total=line_total,
                cost_price=cost,
            )
        )
        total += line_total

        # Buzilgan tovar qoldiqqa qaytmaydi — uni alohida hisobdan
        # chiqarish kerak bo'ladi.
        if payload.restock:
            stock_service.apply_delta(product, line.qty)

    total = money(total)

    doc = SaleReturn(
        store_id=store.id,
        sale_id=sale.id if sale else None,
        customer_id=payload.customer_id or (sale.customer_id if sale else None),
        created_by_id=user.id,
        doc_no=await numbering.next_doc_no(db, store.id, "sale_return"),
        total=total,
        refund_type=payload.refund_type,
        restock=payload.restock,
        reason=payload.reason,
        note=payload.note,
        items=items,
    )
    db.add(doc)

    # Nasiya chekdan qaytarish — pul o'rniga qarz kamayadi.
    if payload.refund_type == "debt" and sale and sale.debt_remaining > 0:
        applied = min(total, sale.debt_remaining)
        sale.debt_remaining = money(sale.debt_remaining - applied)
        if sale.customer_id:
            customer = await db.get(Customer, sale.customer_id)
            if customer:
                customer.debt_total = money(
                    max(Decimal("0"), customer.debt_total - applied)
                )

    await db.commit()
    doc = await _get_sale_return(db, store.id, doc.id)
    return _sale_return_out(doc, sale.receipt_no if sale else None)


@router.get("/sales/by-receipt/{receipt_no}", response_model=dict)
async def find_sale_for_return(
    receipt_no: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_returns")),
):
    """
    Chek raqami bo'yicha qaytarish uchun ma'lumot.

    Har bir satrda "qancha qaytarish mumkin" ko'rsatiladi — kassir
    o'zi hisoblab o'tirmasligi kerak.
    """
    result = await db.execute(
        select(Sale)
        .options(selectinload(Sale.items), selectinload(Sale.customer))
        .where(Sale.store_id == store.id, Sale.receipt_no == receipt_no)
    )
    sale = result.scalars().first()
    if not sale:
        raise HTTPException(status_code=404, detail=f"№{receipt_no} chek topilmadi")
    if sale.is_canceled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Chek bekor qilingan"
        )

    return {
        "sale_id": sale.id,
        "receipt_no": sale.receipt_no,
        "created_at": sale.created_at.isoformat(),
        "customer_id": sale.customer_id,
        "customer_name": sale.customer.name if sale.customer else None,
        "total": str(sale.total),
        "debt_remaining": str(sale.debt_remaining),
        "items": [
            {
                "sale_item_id": i.id,
                "product_id": i.product_id,
                "product_name": i.product_name,
                "unit": i.unit,
                "qty": str(i.qty),
                "price": str(i.price),
                "returned_qty": str(i.returned_qty),
                "returnable_qty": str(i.returnable_qty),
            }
            for i in sale.items
        ],
    }


@router.post("/sales/{doc_id}/cancel", response_model=SaleReturnOut)
async def cancel_sale_return(
    doc_id: int,
    payload: DocCancel,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_returns")),
):
    """Qaytarishni bekor qilish — qoldiq va chek satri holatiga qaytadi."""
    doc = await _get_sale_return(db, store.id, doc_id)
    if doc.is_canceled:
        raise HTTPException(status_code=409, detail="Hujjat allaqachon bekor qilingan")

    if doc.restock:
        products = await stock_service.lock_products(
            db, store.id, [i.product_id for i in doc.items if i.product_id]
        )
        for item in doc.items:
            product = products.get(item.product_id) if item.product_id else None
            if product:
                stock_service.apply_delta(product, -item.qty)

    # Chek satrlaridagi "qaytarilgan" hisoblagichni qaytaramiz.
    item_ids = [i.sale_item_id for i in doc.items if i.sale_item_id]
    if item_ids:
        rows = await db.execute(select(SaleItem).where(SaleItem.id.in_(item_ids)))
        by_id = {i.id: i for i in rows.scalars().all()}
        for item in doc.items:
            target = by_id.get(item.sale_item_id) if item.sale_item_id else None
            if target:
                target.returned_qty = max(Decimal("0"), target.returned_qty - item.qty)

    doc.is_canceled = True
    doc.canceled_at = datetime.now(timezone.utc)
    if payload.reason:
        doc.note = f"{doc.note or ''}\nBekor qilindi: {payload.reason}".strip()

    await db.commit()
    doc = await _get_sale_return(db, store.id, doc_id)
    return _sale_return_out(doc)


# ══════════════════ Yetkazib beruvchiga qaytarish ══════════════════
def _supplier_return_out(doc: SupplierReturn) -> SupplierReturnOut:
    return SupplierReturnOut(
        id=doc.id,
        doc_no=doc.doc_no,
        created_at=doc.created_at,
        supplier_id=doc.supplier_id,
        supplier_name=doc.supplier.name if doc.supplier else None,
        stock_in_id=doc.stock_in_id,
        created_by_name=doc.created_by.full_name if doc.created_by else None,
        total=doc.total,
        settle_type=doc.settle_type,
        reason=doc.reason,
        note=doc.note,
        is_canceled=doc.is_canceled,
        items=[SupplierReturnItemOut.model_validate(i) for i in doc.items],
    )


@router.get("/suppliers", response_model=Page[SupplierReturnOut])
async def list_supplier_returns(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
    supplier_id: Optional[int] = None,
    include_canceled: bool = False,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    stmt = (
        select(SupplierReturn)
        .options(
            selectinload(SupplierReturn.items),
            selectinload(SupplierReturn.supplier),
            selectinload(SupplierReturn.created_by),
        )
        .where(SupplierReturn.store_id == store.id)
    )
    if not include_canceled:
        stmt = stmt.where(SupplierReturn.is_canceled.is_(False))
    if supplier_id:
        stmt = stmt.where(SupplierReturn.supplier_id == supplier_id)

    stmt = stmt.order_by(SupplierReturn.created_at.desc())
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    docs = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size)))
        .scalars()
        .unique()
        .all()
    )
    return Page[SupplierReturnOut](
        items=[_supplier_return_out(d) for d in docs],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.post(
    "/suppliers", response_model=SupplierReturnOut, status_code=status.HTTP_201_CREATED
)
async def create_supplier_return(
    payload: SupplierReturnCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    """
    Tovarni yetkazib beruvchiga qaytarish.

    Qoldiq kamayadi. `settle_type="debt"` bo'lsa qarz kamayadi (odatiy
    hol), `"cash"` bo'lsa yetkazib beruvchi pulni naqd qaytardi degani.
    """
    supplier = await db.get(Supplier, payload.supplier_id)
    if not supplier or supplier.store_id != store.id:
        raise HTTPException(status_code=404, detail="Yetkazib beruvchi topilmadi")

    stock_in_items: dict[int, StockInItem] = {}
    if payload.stock_in_id:
        result = await db.execute(
            select(StockIn)
            .options(selectinload(StockIn.items))
            .where(StockIn.id == payload.stock_in_id, StockIn.store_id == store.id)
        )
        doc_in = result.scalars().first()
        if not doc_in:
            raise HTTPException(status_code=404, detail="Kirim hujjati topilmadi")
        stock_in_items = {i.id: i for i in doc_in.items}

    products = await stock_service.lock_products(
        db, store.id, [line.product_id for line in payload.items]
    )
    allow_negative = stock_service.may_go_negative(store, user)

    items: list[SupplierReturnItem] = []
    total = Decimal("0")

    for line in payload.items:
        product = products[line.product_id]
        stock_service.check_availability(
            product, line.qty, allow_negative=allow_negative
        )

        cost = line.cost_price
        if line.stock_in_item_id is not None:
            source = stock_in_items.get(line.stock_in_item_id)
            if source is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Kirim satri topilmadi",
                )
            remaining = source.qty - source.returned_qty
            if line.qty > remaining:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"«{source.product_name}»: qaytarish mumkin bo'lgan "
                        f"miqdor {remaining}, so'ralgan {line.qty}"
                    ),
                )
            # Qaytarish narxi KELGAN narx bo'yicha — sotuv narxi emas.
            cost = source.cost_price
            source.returned_qty += line.qty
        elif cost is None:
            cost = product.cost_price or Decimal("0")

        line_total = money(cost * line.qty)
        items.append(
            SupplierReturnItem(
                product_id=product.id,
                stock_in_item_id=line.stock_in_item_id,
                product_name=product.name,
                qty=line.qty,
                cost_price=cost,
                total=line_total,
            )
        )
        total += line_total
        stock_service.apply_delta(product, -line.qty)

    total = money(total)

    doc = SupplierReturn(
        store_id=store.id,
        supplier_id=supplier.id,
        stock_in_id=payload.stock_in_id,
        created_by_id=user.id,
        doc_no=await numbering.next_doc_no(db, store.id, "supplier_return"),
        total=total,
        settle_type=payload.settle_type,
        reason=payload.reason,
        note=payload.note,
        items=items,
    )
    db.add(doc)

    if payload.settle_type == "debt":
        supplier.debt_total = money(max(Decimal("0"), supplier.debt_total - total))
        # Aniq hujjat ko'rsatilgan bo'lsa, o'sha hujjatning qarzi kamayadi.
        if payload.stock_in_id:
            doc_in = await db.get(StockIn, payload.stock_in_id)
            if doc_in:
                doc_in.debt_remaining = money(
                    max(Decimal("0"), doc_in.debt_remaining - total)
                )

    await db.commit()
    doc = await _get_supplier_return(db, store.id, doc.id)
    return _supplier_return_out(doc)


@router.post("/suppliers/{doc_id}/cancel", response_model=SupplierReturnOut)
async def cancel_supplier_return(
    doc_id: int,
    payload: DocCancel,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    doc = await _get_supplier_return(db, store.id, doc_id)
    if doc.is_canceled:
        raise HTTPException(status_code=409, detail="Hujjat allaqachon bekor qilingan")

    products = await stock_service.lock_products(
        db, store.id, [i.product_id for i in doc.items if i.product_id]
    )
    for item in doc.items:
        product = products.get(item.product_id) if item.product_id else None
        if product:
            stock_service.apply_delta(product, item.qty)

    item_ids = [i.stock_in_item_id for i in doc.items if i.stock_in_item_id]
    if item_ids:
        rows = await db.execute(
            select(StockInItem).where(StockInItem.id.in_(item_ids))
        )
        by_id = {i.id: i for i in rows.scalars().all()}
        for item in doc.items:
            source = by_id.get(item.stock_in_item_id) if item.stock_in_item_id else None
            if source:
                source.returned_qty = max(Decimal("0"), source.returned_qty - item.qty)

    if doc.settle_type == "debt" and doc.supplier_id:
        supplier = await db.get(Supplier, doc.supplier_id)
        if supplier:
            supplier.debt_total = money(supplier.debt_total + doc.total)

    doc.is_canceled = True
    doc.canceled_at = datetime.now(timezone.utc)
    if payload.reason:
        doc.note = f"{doc.note or ''}\nBekor qilindi: {payload.reason}".strip()

    await db.commit()
    doc = await _get_supplier_return(db, store.id, doc_id)
    return _supplier_return_out(doc)


# --- Yordamchilar -------------------------------------------------------------
async def _get_sale(db: AsyncSession, store_id: int, sale_id: int) -> Sale:
    result = await db.execute(
        select(Sale)
        .options(selectinload(Sale.items))
        .where(Sale.id == sale_id, Sale.store_id == store_id)
    )
    sale = result.scalars().first()
    if not sale:
        raise HTTPException(status_code=404, detail="Chek topilmadi")
    return sale


async def _get_sale_return(db: AsyncSession, store_id: int, doc_id: int) -> SaleReturn:
    result = await db.execute(
        select(SaleReturn)
        .options(
            selectinload(SaleReturn.items),
            selectinload(SaleReturn.customer),
            selectinload(SaleReturn.created_by),
        )
        .where(SaleReturn.id == doc_id, SaleReturn.store_id == store_id)
    )
    doc = result.scalars().first()
    if not doc:
        raise HTTPException(status_code=404, detail="Qaytarish hujjati topilmadi")
    return doc


async def _get_supplier_return(
    db: AsyncSession, store_id: int, doc_id: int
) -> SupplierReturn:
    result = await db.execute(
        select(SupplierReturn)
        .options(
            selectinload(SupplierReturn.items),
            selectinload(SupplierReturn.supplier),
            selectinload(SupplierReturn.created_by),
        )
        .where(SupplierReturn.id == doc_id, SupplierReturn.store_id == store_id)
    )
    doc = result.scalars().first()
    if not doc:
        raise HTTPException(status_code=404, detail="Qaytarish hujjati topilmadi")
    return doc


def _day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def _day_end(d: date) -> datetime:
    return datetime.combine(d, time.max, tzinfo=timezone.utc)

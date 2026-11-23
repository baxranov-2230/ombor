"""Hisobdan chiqarish va inventarizatsiya (audit)."""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.db.session import get_db
from app.models.stock import Audit, AuditItem, WriteOff, WriteOffItem
from app.schemas.common import Page
from app.schemas.stock import (
    AuditCreate,
    AuditItemOut,
    AuditItemUpdate,
    AuditOut,
    DocCancel,
    WriteOffCreate,
    WriteOffItemOut,
    WriteOffOut,
)
from app.services import numbering, stock as stock_service
from app.services.sales import money

router = APIRouter()


# ══════════════════════════ Hisobdan chiqarish ══════════════════════════
def _writeoff_out(doc: WriteOff) -> WriteOffOut:
    return WriteOffOut(
        id=doc.id,
        doc_no=doc.doc_no,
        created_at=doc.created_at,
        created_by_name=doc.created_by.full_name if doc.created_by else None,
        reason=doc.reason,
        note=doc.note,
        total_cost=doc.total_cost,
        is_canceled=doc.is_canceled,
        items=[WriteOffItemOut.model_validate(i) for i in doc.items],
    )


@router.get("/write-offs", response_model=Page[WriteOffOut])
async def list_write_offs(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
    reason: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    include_canceled: bool = False,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    stmt = (
        select(WriteOff)
        .options(selectinload(WriteOff.items), selectinload(WriteOff.created_by))
        .where(WriteOff.store_id == store.id)
    )
    if not include_canceled:
        stmt = stmt.where(WriteOff.is_canceled.is_(False))
    if reason:
        stmt = stmt.where(WriteOff.reason == reason)
    if date_from:
        stmt = stmt.where(WriteOff.created_at >= _day_start(date_from))
    if date_to:
        stmt = stmt.where(WriteOff.created_at <= _day_end(date_to))

    stmt = stmt.order_by(WriteOff.created_at.desc())
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    docs = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size)))
        .scalars()
        .unique()
        .all()
    )
    return Page[WriteOffOut](
        items=[_writeoff_out(d) for d in docs],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.post(
    "/write-offs", response_model=WriteOffOut, status_code=status.HTTP_201_CREATED
)
async def create_write_off(
    payload: WriteOffCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    """
    Tovarni hisobdan chiqarish.

    Zarar TANNARX bo'yicha hisoblanadi: hisobdan chiqarilgan tovardan
    foyda yo'q, faqat u do'konga qancha turgani muhim.
    """
    merged: dict[int, Decimal] = {}
    for line in payload.items:
        merged[line.product_id] = merged.get(line.product_id, Decimal("0")) + line.qty

    products = await stock_service.lock_products(db, store.id, merged.keys())
    allow_negative = stock_service.may_go_negative(store, user)

    items: list[WriteOffItem] = []
    total_cost = Decimal("0")

    for product_id, qty in merged.items():
        product = products[product_id]
        stock_service.check_fractional(product, qty)
        stock_service.check_availability(product, qty, allow_negative=allow_negative)

        cost = product.cost_price or Decimal("0")
        line_cost = money(cost * qty)

        items.append(
            WriteOffItem(
                product_id=product.id,
                product_name=product.name,
                qty=qty,
                cost_price=cost,
                total_cost=line_cost,
            )
        )
        total_cost += line_cost
        stock_service.apply_delta(product, -qty)

    doc = WriteOff(
        store_id=store.id,
        created_by_id=user.id,
        doc_no=await numbering.next_doc_no(db, store.id, "write_off"),
        reason=payload.reason,
        note=payload.note,
        total_cost=money(total_cost),
        items=items,
    )
    db.add(doc)
    await db.commit()

    doc = await _get_writeoff(db, store.id, doc.id)
    return _writeoff_out(doc)


@router.post("/write-offs/{doc_id}/cancel", response_model=WriteOffOut)
async def cancel_write_off(
    doc_id: int,
    payload: DocCancel,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    """Hisobdan chiqarishni bekor qilish — tovar qoldiqqa qaytadi."""
    doc = await _get_writeoff(db, store.id, doc_id)
    if doc.is_canceled:
        raise HTTPException(status_code=409, detail="Hujjat allaqachon bekor qilingan")

    products = await stock_service.lock_products(
        db, store.id, [i.product_id for i in doc.items if i.product_id]
    )
    for item in doc.items:
        product = products.get(item.product_id) if item.product_id else None
        if product:
            stock_service.apply_delta(product, item.qty)

    doc.is_canceled = True
    doc.canceled_at = datetime.now(timezone.utc)
    if payload.reason:
        doc.note = f"{doc.note or ''}\nBekor qilindi: {payload.reason}".strip()

    await db.commit()
    doc = await _get_writeoff(db, store.id, doc_id)
    return _writeoff_out(doc)


# ══════════════════════════ Inventarizatsiya ══════════════════════════
def _audit_out(doc: Audit) -> AuditOut:
    return AuditOut(
        id=doc.id,
        doc_no=doc.doc_no,
        title=doc.title,
        created_at=doc.created_at,
        created_by_name=doc.created_by.full_name if doc.created_by else None,
        note=doc.note,
        shortage_total=doc.shortage_total,
        surplus_total=doc.surplus_total,
        is_applied=doc.is_applied,
        applied_at=doc.applied_at,
        is_canceled=doc.is_canceled,
        items=[
            AuditItemOut(
                id=i.id,
                product_id=i.product_id,
                product_name=i.product_name,
                expected_qty=i.expected_qty,
                actual_qty=i.actual_qty,
                diff_qty=i.diff_qty,
                cost_price=i.cost_price,
            )
            for i in doc.items
        ],
    )


@router.get("/audits", response_model=Page[AuditOut])
async def list_audits(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_inventory")),
    only_draft: bool = False,
    include_canceled: bool = False,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    stmt = (
        select(Audit)
        .options(selectinload(Audit.items), selectinload(Audit.created_by))
        .where(Audit.store_id == store.id)
    )
    if not include_canceled:
        stmt = stmt.where(Audit.is_canceled.is_(False))
    if only_draft:
        stmt = stmt.where(Audit.is_applied.is_(False))

    stmt = stmt.order_by(Audit.created_at.desc())
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    docs = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size)))
        .scalars()
        .unique()
        .all()
    )
    return Page[AuditOut](
        items=[_audit_out(d) for d in docs],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.get("/audits/{doc_id}", response_model=AuditOut)
async def get_audit(
    doc_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_inventory")),
):
    return _audit_out(await _get_audit(db, store.id, doc_id))


@router.post("/audits", response_model=AuditOut, status_code=status.HTTP_201_CREATED)
async def create_audit(
    payload: AuditCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_inventory")),
):
    """
    Inventarizatsiya hujjati.

    `apply_now=False` bo'lsa qoralama bo'lib qoladi va qoldiqlarga
    tegmaydi: sanash bir necha soat davom etishi mumkin va shu vaqt
    ichida savdo to'xtab qolmasligi kerak.

    Hisobdagi qoldiq (`expected_qty`) hujjat TUZILGAN paytda qotiriladi:
    tasdiqlash vaqtida qayta o'qilsa, sanash davomida bo'lgan savdo
    kamomad bo'lib ko'rinardi.
    """
    merged = {line.product_id: line.actual_qty for line in payload.items}
    products = await stock_service.lock_products(db, store.id, merged.keys())

    items = [
        AuditItem(
            product_id=products[pid].id,
            product_name=products[pid].name,
            expected_qty=products[pid].stock or Decimal("0"),
            actual_qty=actual,
            cost_price=products[pid].cost_price or Decimal("0"),
        )
        for pid, actual in merged.items()
    ]

    doc = Audit(
        store_id=store.id,
        created_by_id=user.id,
        doc_no=await numbering.next_doc_no(db, store.id, "audit"),
        title=payload.title,
        note=payload.note,
        items=items,
    )
    db.add(doc)
    await db.flush()

    if payload.apply_now:
        await _apply_audit(db, store.id, doc)

    await db.commit()
    doc = await _get_audit(db, store.id, doc.id)
    return _audit_out(doc)


@router.patch("/audits/{doc_id}", response_model=AuditOut)
async def update_audit_items(
    doc_id: int,
    payload: AuditItemUpdate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_inventory")),
):
    """
    Qoralamadagi sanoq natijalarini to'ldirish.

    Tasdiqlangan hujjat o'zgarmaydi: u allaqachon qoldiqlarga ta'sir
    qilgan, va uni tahrirlash hisobni tiklab bo'lmas holga keltirardi.
    """
    doc = await _get_audit(db, store.id, doc_id)
    if doc.is_applied:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tasdiqlangan hujjatni tahrirlab bo'lmaydi",
        )
    if doc.is_canceled:
        raise HTTPException(status_code=409, detail="Hujjat bekor qilingan")

    by_product = {i.product_id: i for i in doc.items}
    new_ids = [
        line.product_id for line in payload.items if line.product_id not in by_product
    ]
    products = await stock_service.lock_products(db, store.id, new_ids) if new_ids else {}

    for line in payload.items:
        existing = by_product.get(line.product_id)
        if existing:
            existing.actual_qty = line.actual_qty
        else:
            p = products[line.product_id]
            doc.items.append(
                AuditItem(
                    product_id=p.id,
                    product_name=p.name,
                    expected_qty=p.stock or Decimal("0"),
                    actual_qty=line.actual_qty,
                    cost_price=p.cost_price or Decimal("0"),
                )
            )

    await db.commit()
    doc = await _get_audit(db, store.id, doc_id)
    return _audit_out(doc)


@router.post("/audits/{doc_id}/apply", response_model=AuditOut)
async def apply_audit(
    doc_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_inventory")),
):
    """Inventarizatsiyani tasdiqlash — qoldiqlar haqiqiy songa tenglashadi."""
    doc = await _get_audit(db, store.id, doc_id)
    if doc.is_applied:
        raise HTTPException(status_code=409, detail="Hujjat allaqachon tasdiqlangan")
    if doc.is_canceled:
        raise HTTPException(status_code=409, detail="Hujjat bekor qilingan")

    await _apply_audit(db, store.id, doc)
    await db.commit()
    doc = await _get_audit(db, store.id, doc_id)
    return _audit_out(doc)


@router.post("/audits/{doc_id}/cancel", response_model=AuditOut)
async def cancel_audit(
    doc_id: int,
    payload: DocCancel,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_inventory")),
):
    """
    Auditni bekor qilish.

    Faqat TASDIQLANMAGAN hujjat bekor qilinadi. Tasdiqlangan audit
    qoldiqni "haqiqiy" songa tenglashtirgan, va uni orqaga qaytarish
    oradan o'tgan savdolarni hisobga olmagan holda noto'g'ri qoldiq
    berardi. Xato bo'lsa — yangi audit tuziladi.
    """
    doc = await _get_audit(db, store.id, doc_id)
    if doc.is_applied:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Tasdiqlangan auditni bekor qilib bo'lmaydi — "
                "to'g'ri qoldiq uchun yangi audit tuzing."
            ),
        )

    doc.is_canceled = True
    if payload.reason:
        doc.note = f"{doc.note or ''}\nBekor qilindi: {payload.reason}".strip()
    await db.commit()
    doc = await _get_audit(db, store.id, doc_id)
    return _audit_out(doc)


async def _apply_audit(db: AsyncSession, store_id: int, doc: Audit) -> None:
    """Qoldiqlarni sanoq natijasiga tenglashtiradi va farqni hisoblaydi."""
    products = await stock_service.lock_products(
        db, store_id, [i.product_id for i in doc.items if i.product_id]
    )

    shortage = Decimal("0")
    surplus = Decimal("0")

    for item in doc.items:
        product = products.get(item.product_id) if item.product_id else None
        if not product:
            continue

        diff = item.actual_qty - item.expected_qty
        value = money(abs(diff) * (item.cost_price or Decimal("0")))
        if diff < 0:
            shortage += value
        elif diff > 0:
            surplus += value

        product.stock = item.actual_qty

    doc.shortage_total = money(shortage)
    doc.surplus_total = money(surplus)
    doc.is_applied = True
    doc.applied_at = datetime.now(timezone.utc)
    await db.flush()


# --- Yordamchilar -------------------------------------------------------------
async def _get_writeoff(db: AsyncSession, store_id: int, doc_id: int) -> WriteOff:
    result = await db.execute(
        select(WriteOff)
        .options(selectinload(WriteOff.items), selectinload(WriteOff.created_by))
        .where(WriteOff.id == doc_id, WriteOff.store_id == store_id)
    )
    doc = result.scalars().first()
    if not doc:
        raise HTTPException(status_code=404, detail="Hujjat topilmadi")
    return doc


async def _get_audit(db: AsyncSession, store_id: int, doc_id: int) -> Audit:
    result = await db.execute(
        select(Audit)
        .options(selectinload(Audit.items), selectinload(Audit.created_by))
        .where(Audit.id == doc_id, Audit.store_id == store_id)
    )
    doc = result.scalars().first()
    if not doc:
        raise HTTPException(status_code=404, detail="Audit topilmadi")
    return doc


def _day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def _day_end(d: date) -> datetime:
    return datetime.combine(d, time.max, tzinfo=timezone.utc)

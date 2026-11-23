"""Yetkazib beruvchilar va ularga to'lovlar."""

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import lazyload

from app.api import deps
from app.db.session import get_db
from app.models.partner import Supplier
from app.models.returns import SupplierPayment, SupplierReturn
from app.models.stock import StockIn
from app.models.user import User
from app.schemas.common import Message, Page
from app.schemas.partner import SupplierCreate, SupplierOut, SupplierUpdate
from app.schemas.returns import SupplierPaymentCreate, SupplierPaymentOut
from app.services.sales import money

router = APIRouter()


@router.get("", response_model=Page[SupplierOut])
async def list_suppliers(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
    q: Optional[str] = None,
    only_debtors: bool = False,
    include_archived: bool = False,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=200),
):
    stmt = select(Supplier).where(Supplier.store_id == store.id)

    if not include_archived:
        stmt = stmt.where(Supplier.is_archived.is_(False))
    if only_debtors:
        stmt = stmt.where(Supplier.debt_total > 0)
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(or_(Supplier.name.ilike(term), Supplier.phone.ilike(term)))

    stmt = stmt.order_by(Supplier.debt_total.desc(), Supplier.name.asc())

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    suppliers = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size))).scalars().all()
    )
    return Page[SupplierOut](
        items=[SupplierOut.model_validate(s) for s in suppliers],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.get("/{supplier_id}", response_model=SupplierOut)
async def get_supplier(
    supplier_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    """Yetkazib beruvchi kartochkasi — xaridlar va qaytarishlar jamlanmasi bilan."""
    supplier = await _get_owned(db, store.id, supplier_id)

    purchases = (
        await db.execute(
            select(
                func.coalesce(func.sum(StockIn.total), 0),
                func.count(StockIn.id),
                func.max(StockIn.created_at),
            ).where(
                StockIn.supplier_id == supplier.id, StockIn.is_canceled.is_(False)
            )
        )
    ).one()

    returned = await db.scalar(
        select(func.coalesce(func.sum(SupplierReturn.total), 0)).where(
            SupplierReturn.supplier_id == supplier.id,
            SupplierReturn.is_canceled.is_(False),
        )
    )

    out = SupplierOut.model_validate(supplier)
    out.purchase_total = Decimal(purchases[0] or 0)
    out.purchase_count = int(purchases[1] or 0)
    out.last_purchase_at = purchases[2]
    out.return_total = Decimal(returned or 0)
    return out


@router.post("", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
async def create_supplier(
    payload: SupplierCreate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    supplier = Supplier(store_id=store.id, **payload.model_dump())
    db.add(supplier)
    await db.commit()
    await db.refresh(supplier)
    return SupplierOut.model_validate(supplier)


@router.patch("/{supplier_id}", response_model=SupplierOut)
async def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    supplier = await _get_owned(db, store.id, supplier_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)
    await db.commit()
    await db.refresh(supplier)
    return SupplierOut.model_validate(supplier)


@router.delete("/{supplier_id}", response_model=Message)
async def delete_supplier(
    supplier_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    """
    Yetkazib beruvchini o'chirish.

    Qarzi bor yoki kirim hujjatlari bo'lgan yetkazib beruvchi
    ARXIVLANADI — hujjatlardagi bog'lanish uzilib qolmasligi kerak.
    """
    supplier = await _get_owned(db, store.id, supplier_id)

    if supplier.debt_total > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"«{supplier.name}» ga {supplier.debt_total} qarz bor. "
                f"Avval hisob-kitobni yoping."
            ),
        )

    docs = await db.scalar(
        select(func.count()).select_from(StockIn).where(StockIn.supplier_id == supplier.id)
    )
    if docs:
        supplier.is_archived = True
        await db.commit()
        return Message(detail=f"«{supplier.name}» arxivga olindi")

    name = supplier.name
    await db.delete(supplier)
    await db.commit()
    return Message(detail=f"«{name}» o'chirildi")


# --- To'lovlar ----------------------------------------------------------------
@router.get("/{supplier_id}/payments", response_model=list[SupplierPaymentOut])
async def list_payments(
    supplier_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    supplier = await _get_owned(db, store.id, supplier_id)

    rows = (
        await db.execute(
            select(SupplierPayment)
            .where(
                SupplierPayment.supplier_id == supplier.id,
                SupplierPayment.is_canceled.is_(False),
            )
            .order_by(SupplierPayment.created_at.desc())
        )
    ).scalars().all()

    doc_nos = await _doc_numbers(db, {p.stock_in_id for p in rows if p.stock_in_id})
    names = await _user_names(db, {p.created_by_id for p in rows if p.created_by_id})

    return [
        SupplierPaymentOut(
            id=p.id,
            supplier_id=p.supplier_id,
            supplier_name=supplier.name,
            stock_in_id=p.stock_in_id,
            stock_in_doc_no=doc_nos.get(p.stock_in_id),
            amount=p.amount,
            payment_type=p.payment_type,
            note=p.note,
            created_at=p.created_at,
            created_by_name=names.get(p.created_by_id),
            is_canceled=p.is_canceled,
        )
        for p in rows
    ]


@router.post(
    "/payments", response_model=SupplierPaymentOut, status_code=status.HTTP_201_CREATED
)
async def pay_supplier(
    payload: SupplierPaymentCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    """
    Yetkazib beruvchiga to'lov.

    Hujjat ko'rsatilsa — aynan o'sha partiyaning qarzi kamayadi.
    Ko'rsatilmasa — eng eski qarzlardan boshlab yopiladi (FIFO):
    do'kon "umuman qarzdan" to'laganda mantiqiy tartib shu.
    """
    supplier = await _get_owned(db, store.id, payload.supplier_id)
    amount = money(payload.amount)

    if amount > supplier.debt_total:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"To'lov qarzdan ko'p: qarz {supplier.debt_total}, "
                f"to'lov {amount}"
            ),
        )

    if payload.stock_in_id:
        doc = await db.get(StockIn, payload.stock_in_id)
        if not doc or doc.store_id != store.id or doc.supplier_id != supplier.id:
            raise HTTPException(status_code=404, detail="Kirim hujjati topilmadi")
        if amount > doc.debt_remaining:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"№{doc.doc_no} hujjat bo'yicha qarz {doc.debt_remaining}, "
                    f"to'lov {amount}"
                ),
            )
        doc.paid_amount = money(doc.paid_amount + amount)
        doc.debt_remaining = money(doc.debt_remaining - amount)
    else:
        # FIFO: eng eski to'lanmagan hujjatlardan boshlab yopamiz.
        #
        # `lazyload("*")` — hujjat modelida bog'lanishlar `lazy="selectin"`
        # bilan e'lon qilingan bo'lsa ham, bu yerda ular umuman kerak
        # emas: bizga faqat qarz ustunlari va qatorni qulflash lozim.
        # Bog'lanishlarni yuklamaslik ortiqcha so'rovlarni ham oldini
        # oladi.
        unpaid = (
            await db.execute(
                select(StockIn)
                .options(lazyload("*"))
                .where(
                    StockIn.supplier_id == supplier.id,
                    StockIn.debt_remaining > 0,
                    StockIn.is_canceled.is_(False),
                )
                .order_by(StockIn.created_at.asc())
                .with_for_update()
            )
        ).scalars().all()

        left = amount
        for doc in unpaid:
            if left <= 0:
                break
            applied = min(left, doc.debt_remaining)
            doc.paid_amount = money(doc.paid_amount + applied)
            doc.debt_remaining = money(doc.debt_remaining - applied)
            left -= applied

    supplier.debt_total = money(max(Decimal("0"), supplier.debt_total - amount))

    payment = SupplierPayment(
        store_id=store.id,
        supplier_id=supplier.id,
        stock_in_id=payload.stock_in_id,
        created_by_id=user.id,
        amount=amount,
        payment_type=payload.payment_type,
        note=payload.note,
    )
    db.add(payment)
    await db.commit()
    await db.refresh(payment)

    return SupplierPaymentOut(
        id=payment.id,
        supplier_id=payment.supplier_id,
        supplier_name=supplier.name,
        stock_in_id=payment.stock_in_id,
        amount=payment.amount,
        payment_type=payment.payment_type,
        note=payment.note,
        created_at=payment.created_at,
        created_by_name=user.full_name,
        is_canceled=False,
    )


@router.post("/payments/{payment_id}/cancel", response_model=Message)
async def cancel_payment(
    payment_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_stock_in")),
):
    """
    To'lovni bekor qilish.

    Hujjatga bog'langan to'lov o'sha hujjatning qarzini tiklaydi.
    Bog'lanmagan (FIFO) to'lovda faqat umumiy qarz tiklanadi: pul
    qaysi hujjatlarga qanday taqsimlangani saqlanmagan, va uni
    taxmin qilib tiklash haqiqiy holatdan uzoqlashtirardi.
    """
    payment = await db.get(SupplierPayment, payment_id)
    if not payment or payment.store_id != store.id:
        raise HTTPException(status_code=404, detail="To'lov topilmadi")
    if payment.is_canceled:
        raise HTTPException(status_code=409, detail="To'lov allaqachon bekor qilingan")

    supplier = await db.get(Supplier, payment.supplier_id)
    if supplier:
        supplier.debt_total = money(supplier.debt_total + payment.amount)

    if payment.stock_in_id:
        doc = await db.get(StockIn, payment.stock_in_id)
        if doc:
            doc.paid_amount = money(max(Decimal("0"), doc.paid_amount - payment.amount))
            doc.debt_remaining = money(doc.debt_remaining + payment.amount)

    payment.is_canceled = True
    await db.commit()
    return Message(detail="To'lov bekor qilindi")


# --- Yordamchilar -------------------------------------------------------------
async def _get_owned(db: AsyncSession, store_id: int, supplier_id: int) -> Supplier:
    result = await db.execute(
        select(Supplier).where(
            Supplier.id == supplier_id, Supplier.store_id == store_id
        )
    )
    supplier = result.scalars().first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Yetkazib beruvchi topilmadi")
    return supplier


async def _doc_numbers(db: AsyncSession, ids: set[int]) -> dict[int, int]:
    if not ids:
        return {}
    rows = await db.execute(
        select(StockIn.id, StockIn.doc_no).where(StockIn.id.in_(ids))
    )
    return {r[0]: r[1] for r in rows.all()}


async def _user_names(db: AsyncSession, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = await db.execute(select(User.id, User.full_name).where(User.id.in_(ids)))
    return {r[0]: r[1] for r in rows.all()}

"""
Statistika hisoblash.

Barcha so'rovlar bitta davr uchun bir marta bajariladi va bitta javobga
yig'iladi: statistika ekrani ochilganda yettita alohida so'rov yubormaslik
kerak — ularning har biri bir xil jadvallarni bir xil shart bo'yicha
skanerlaydi.

Bekor qilingan cheklar HAMMA JOYDA chetlab o'tiladi (`is_canceled=False`).
Bu shart bitta joyda — `_sales_filter()` da — turadi, aks holda uni
o'nta so'rovning birortasida unutish yetarli bo'lardi.
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import Select, and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import Category, Product
from app.models.finance import Expense
from app.models.returns import SaleReturn
from app.models.sale import DebtPayment, Sale, SaleItem
from app.models.shop import Order
from app.models.user import User
from app.schemas.stats import (
    CategorySlice,
    DashboardResponse,
    EmployeeRow,
    KpiBlock,
    PaymentSlice,
    SeriesPoint,
    StatsResponse,
    TopProductRow,
)

ZERO = Decimal("0")


def day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def day_end(d: date) -> datetime:
    """Kunning oxiri — INKLYUZIV (23:59:59.999999)."""
    return datetime.combine(d, time.max, tzinfo=timezone.utc)


def _sales_filter(store_id: int, date_from: date, date_to: date):
    """Barcha savdo so'rovlari uchun umumiy shart."""
    return and_(
        Sale.store_id == store_id,
        Sale.is_canceled.is_(False),
        Sale.created_at >= day_start(date_from),
        Sale.created_at <= day_end(date_to),
    )


async def build_stats(
    db: AsyncSession,
    *,
    store_id: int,
    date_from: date,
    date_to: date,
    show_profit: bool,
    group_by: str = "day",
) -> StatsResponse:
    """Statistika ekranining butun mazmuni."""
    where = _sales_filter(store_id, date_from, date_to)

    kpi = await _kpi(db, store_id, date_from, date_to, where, show_profit)
    series = await _series(db, where, show_profit, group_by)
    payments = await _payments(db, where, kpi.revenue)
    categories = await _categories(db, where, show_profit, kpi.revenue)
    employees = await _employees(db, where, show_profit)
    top = await _top_products(db, where, show_profit)

    return StatsResponse(
        date_from=date_from,
        date_to=date_to,
        kpi=kpi,
        series=series,
        payments=payments,
        categories=categories,
        employees=employees,
        top_products=top,
    )


async def _kpi(
    db: AsyncSession,
    store_id: int,
    date_from: date,
    date_to: date,
    where,
    show_profit: bool,
) -> KpiBlock:
    row = (
        await db.execute(
            select(
                func.coalesce(func.sum(Sale.total), 0),
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.cost_total), 0),
                func.coalesce(func.sum(Sale.profit_total), 0),
                func.coalesce(func.sum(Sale.debt_amount), 0),
            ).where(where)
        )
    ).one()

    revenue, receipts, cost, profit, debt_issued = (
        Decimal(row[0] or 0),
        int(row[1] or 0),
        Decimal(row[2] or 0),
        Decimal(row[3] or 0),
        Decimal(row[4] or 0),
    )

    items_sold = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(SaleItem.qty), 0))
            .select_from(SaleItem)
            .join(Sale, SaleItem.sale_id == Sale.id)
            .where(where)
        )
        or 0
    )

    returns_total = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(SaleReturn.total), 0)).where(
                SaleReturn.store_id == store_id,
                SaleReturn.is_canceled.is_(False),
                SaleReturn.created_at >= day_start(date_from),
                SaleReturn.created_at <= day_end(date_to),
            )
        )
        or 0
    )

    # Xarajat SANA bo'yicha (`spent_on`), yozuv kiritilgan vaqt bo'yicha
    # emas: kechagi taksini bugun kiritish odatiy hol.
    expenses_total = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(Expense.amount), 0)).where(
                Expense.store_id == store_id,
                Expense.spent_on >= date_from,
                Expense.spent_on <= date_to,
            )
        )
        or 0
    )

    debt_collected = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(DebtPayment.amount), 0)).where(
                DebtPayment.store_id == store_id,
                DebtPayment.created_at >= day_start(date_from),
                DebtPayment.created_at <= day_end(date_to),
            )
        )
        or 0
    )

    kpi = KpiBlock(
        revenue=revenue,
        receipts=receipts,
        avg_receipt=(revenue / receipts).quantize(Decimal("0.01")) if receipts else ZERO,
        items_sold=items_sold,
        returns_total=returns_total,
        expenses_total=expenses_total,
        debt_issued=debt_issued,
        debt_collected=debt_collected,
    )

    if show_profit:
        kpi.cost = cost
        kpi.profit = profit
        kpi.margin_percent = (
            (profit / revenue * 100).quantize(Decimal("0.01")) if revenue else ZERO
        )
        # Sof natija: foydadan xarajat va qaytarishlar ayiriladi.
        kpi.net_profit = profit - expenses_total - returns_total

    return kpi


async def _series(
    db: AsyncSession, where, show_profit: bool, group_by: str
) -> list[SeriesPoint]:
    """
    Grafik uchun qatorlar.

    `date_trunc` bilan guruhlanadi — Python tomonda kunlarga bo'lish
    butun davr cheklarini xotiraga olib kelishni talab qilardi.
    """
    unit = "hour" if group_by == "hour" else "day"
    bucket = func.date_trunc(unit, Sale.created_at).label("bucket")

    rows = (
        await db.execute(
            select(
                bucket,
                func.coalesce(func.sum(Sale.total), 0),
                func.coalesce(func.sum(Sale.profit_total), 0),
                func.count(Sale.id),
            )
            .where(where)
            .group_by(bucket)
            .order_by(bucket)
        )
    ).all()

    points = []
    for bucket_value, revenue, profit, count in rows:
        label = (
            bucket_value.strftime("%H:00")
            if unit == "hour"
            else bucket_value.strftime("%d.%m")
        )
        points.append(
            SeriesPoint(
                label=label,
                day=bucket_value.date(),
                revenue=Decimal(revenue or 0),
                profit=Decimal(profit or 0) if show_profit else None,
                receipts=int(count or 0),
            )
        )
    return points


async def _payments(db: AsyncSession, where, revenue: Decimal) -> list[PaymentSlice]:
    """
    To'lov turlari bo'yicha taqsimot.

    Chekning `payment_type` maydoni emas, HAQIQIY summalar bo'yicha:
    aralash to'lovda bitta chek ham naqdga, ham kartaga tushadi va uni
    bitta turga yozib bo'lmaydi.
    """
    row = (
        await db.execute(
            select(
                func.coalesce(func.sum(Sale.paid_cash), 0),
                func.coalesce(func.sum(Sale.paid_card), 0),
                func.coalesce(func.sum(Sale.paid_transfer), 0),
                func.coalesce(func.sum(Sale.debt_amount), 0),
                func.sum(case((Sale.paid_cash > 0, 1), else_=0)),
                func.sum(case((Sale.paid_card > 0, 1), else_=0)),
                func.sum(case((Sale.paid_transfer > 0, 1), else_=0)),
                func.sum(case((Sale.debt_amount > 0, 1), else_=0)),
            ).where(where)
        )
    ).one()

    pairs = [
        ("cash", Decimal(row[0] or 0), int(row[4] or 0)),
        ("card", Decimal(row[1] or 0), int(row[5] or 0)),
        ("transfer", Decimal(row[2] or 0), int(row[6] or 0)),
        ("debt", Decimal(row[3] or 0), int(row[7] or 0)),
    ]

    total = sum(p[1] for p in pairs) or Decimal("1")
    return [
        PaymentSlice(
            payment_type=name,
            total=value,
            count=count,
            percent=(value / total * 100).quantize(Decimal("0.01")),
        )
        for name, value, count in pairs
        if value > 0
    ]


async def _categories(
    db: AsyncSession, where, show_profit: bool, revenue: Decimal
) -> list[CategorySlice]:
    profit_expr = func.sum(
        (SaleItem.price - SaleItem.cost_price) * SaleItem.qty - SaleItem.discount
    )

    rows = (
        await db.execute(
            select(
                Category.id,
                func.coalesce(Category.name, "Kategoriyasiz"),
                func.coalesce(func.sum(SaleItem.total), 0),
                func.coalesce(func.sum(SaleItem.qty), 0),
                func.coalesce(profit_expr, 0),
            )
            .select_from(SaleItem)
            .join(Sale, SaleItem.sale_id == Sale.id)
            .outerjoin(Product, SaleItem.product_id == Product.id)
            .outerjoin(Category, Product.category_id == Category.id)
            .where(where)
            .group_by(Category.id, Category.name)
            .order_by(func.sum(SaleItem.total).desc())
        )
    ).all()

    base = revenue or Decimal("1")
    return [
        CategorySlice(
            category_id=cat_id,
            category_name=name,
            revenue=Decimal(rev or 0),
            qty=Decimal(qty or 0),
            profit=Decimal(profit or 0) if show_profit else None,
            percent=(Decimal(rev or 0) / base * 100).quantize(Decimal("0.01")),
        )
        for cat_id, name, rev, qty, profit in rows
    ]


async def _employees(db: AsyncSession, where, show_profit: bool) -> list[EmployeeRow]:
    rows = (
        await db.execute(
            select(
                User.id,
                User.full_name,
                User.role_title,
                func.coalesce(func.sum(Sale.total), 0),
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.profit_total), 0),
                func.coalesce(func.sum(Sale.paid_cash), 0),
                func.coalesce(func.sum(Sale.paid_card), 0),
                func.coalesce(func.sum(Sale.debt_amount), 0),
            )
            .select_from(Sale)
            .outerjoin(User, Sale.seller_id == User.id)
            .where(where)
            .group_by(User.id, User.full_name, User.role_title)
            .order_by(func.sum(Sale.total).desc())
        )
    ).all()

    result = []
    for uid, name, role, revenue, count, profit, cash, card, debt in rows:
        revenue = Decimal(revenue or 0)
        count = int(count or 0)
        result.append(
            EmployeeRow(
                user_id=uid,
                name=name or "O'chirilgan xodim",
                role_title=role,
                revenue=revenue,
                receipts=count,
                avg_receipt=(revenue / count).quantize(Decimal("0.01")) if count else ZERO,
                profit=Decimal(profit or 0) if show_profit else None,
                cash_total=Decimal(cash or 0),
                card_total=Decimal(card or 0),
                debt_total=Decimal(debt or 0),
            )
        )
    return result


async def _top_products(
    db: AsyncSession, where, show_profit: bool, limit: int = 20
) -> list[TopProductRow]:
    profit_expr = func.sum(
        (SaleItem.price - SaleItem.cost_price) * SaleItem.qty - SaleItem.discount
    )

    rows = (
        await db.execute(
            select(
                SaleItem.product_id,
                SaleItem.product_name,
                func.coalesce(func.sum(SaleItem.qty), 0),
                func.coalesce(func.sum(SaleItem.total), 0),
                func.coalesce(profit_expr, 0),
            )
            .select_from(SaleItem)
            .join(Sale, SaleItem.sale_id == Sale.id)
            .where(where)
            .group_by(SaleItem.product_id, SaleItem.product_name)
            .order_by(func.sum(SaleItem.total).desc())
            .limit(limit)
        )
    ).all()

    return [
        TopProductRow(
            product_id=pid,
            name=name,
            qty=Decimal(qty or 0),
            revenue=Decimal(rev or 0),
            profit=Decimal(profit or 0) if show_profit else None,
        )
        for pid, name, qty, rev, profit in rows
    ]


async def build_dashboard(
    db: AsyncSession, *, store_id: int, show_profit: bool, low_threshold: Decimal
) -> DashboardResponse:
    """
    Bosh ekran uchun qisqa jamlanma.

    Kechagi tushum SHU PAYTGACHA hisoblanadi (soat bo'yicha kesilgan):
    bugungi soat 11 dagi savdoni kechagi butun kun bilan solishtirish
    har doim "tushib ketdi" degan noto'g'ri xulosa berardi.
    """
    from app.models.partner import Customer, Supplier
    from app.models.shop import Notification

    today = date.today()
    yesterday = today - timedelta(days=1)
    now = datetime.now(timezone.utc)

    today_row = (
        await db.execute(
            select(
                func.coalesce(func.sum(Sale.total), 0),
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.profit_total), 0),
            ).where(_sales_filter(store_id, today, today))
        )
    ).one()

    yesterday_revenue = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(Sale.total), 0)).where(
                Sale.store_id == store_id,
                Sale.is_canceled.is_(False),
                Sale.created_at >= day_start(yesterday),
                # Kechagi kunning shu soatigacha — adolatli solishtirish.
                Sale.created_at <= day_start(yesterday) + (now - day_start(today)),
            )
        )
        or 0
    )

    debt_total = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(Customer.debt_total), 0)).where(
                Customer.store_id == store_id
            )
        )
        or 0
    )
    supplier_debt = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(Supplier.debt_total), 0)).where(
                Supplier.store_id == store_id
            )
        )
        or 0
    )

    threshold = func.coalesce(Product.low_stock_threshold, low_threshold)
    low_count = int(
        await db.scalar(
            select(func.count())
            .select_from(Product)
            .where(
                Product.store_id == store_id,
                Product.is_active.is_(True),
                Product.stock > 0,
                Product.stock <= threshold,
            )
        )
        or 0
    )
    out_count = int(
        await db.scalar(
            select(func.count())
            .select_from(Product)
            .where(
                Product.store_id == store_id,
                Product.is_active.is_(True),
                Product.stock <= 0,
            )
        )
        or 0
    )

    new_orders = int(
        await db.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.store_id == store_id, Order.status == "new")
        )
        or 0
    )
    unread = int(
        await db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.store_id == store_id, Notification.is_read.is_(False)
            )
        )
        or 0
    )

    return DashboardResponse(
        today_revenue=Decimal(today_row[0] or 0),
        today_receipts=int(today_row[1] or 0),
        today_profit=Decimal(today_row[2] or 0) if show_profit else None,
        yesterday_revenue=yesterday_revenue,
        debt_total=debt_total,
        supplier_debt_total=supplier_debt,
        low_stock_count=low_count,
        out_of_stock_count=out_count,
        new_orders=new_orders,
        unread_notifications=unread,
    )

"""Statistika sxemalari."""

from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class KpiBlock(BaseModel):
    """
    Statistika ekranining yuqori qatori.

    Foydaga tegishli maydonlar `can_view_profit` ruxsatisiz NULL bo'lib
    keladi — xodim tushum va cheklar sonini ko'radi, lekin do'kon qancha
    ishlaganini bilmaydi.
    """

    revenue: Decimal = Decimal("0")
    receipts: int = 0
    avg_receipt: Decimal = Decimal("0")
    items_sold: Decimal = Decimal("0")

    cost: Optional[Decimal] = None
    profit: Optional[Decimal] = None
    margin_percent: Optional[Decimal] = None

    # Savdodan tashqari harakatlar.
    returns_total: Decimal = Decimal("0")
    expenses_total: Decimal = Decimal("0")
    # Sof natija: foyda − xarajat − qaytarish. Faqat foyda ko'rish
    # ruxsati bilan.
    net_profit: Optional[Decimal] = None

    debt_issued: Decimal = Decimal("0")
    debt_collected: Decimal = Decimal("0")


class SeriesPoint(BaseModel):
    """Grafik nuqtasi — bir kun yoki bir soat."""

    label: str
    day: Optional[date] = None
    revenue: Decimal = Decimal("0")
    profit: Optional[Decimal] = None
    receipts: int = 0


class PaymentSlice(BaseModel):
    payment_type: str
    total: Decimal
    count: int
    percent: Decimal = Decimal("0")


class CategorySlice(BaseModel):
    category_id: Optional[int] = None
    category_name: str
    revenue: Decimal
    qty: Decimal
    profit: Optional[Decimal] = None
    percent: Decimal = Decimal("0")


class EmployeeRow(BaseModel):
    user_id: Optional[int] = None
    name: str
    role_title: Optional[str] = None
    revenue: Decimal
    receipts: int
    avg_receipt: Decimal
    profit: Optional[Decimal] = None
    cash_total: Decimal = Decimal("0")
    card_total: Decimal = Decimal("0")
    debt_total: Decimal = Decimal("0")


class TopProductRow(BaseModel):
    product_id: Optional[int] = None
    name: str
    qty: Decimal
    revenue: Decimal
    profit: Optional[Decimal] = None


class StatsResponse(BaseModel):
    """`/stats` javobi — bitta so'rovda butun ekran."""

    date_from: date
    date_to: date
    kpi: KpiBlock
    series: list[SeriesPoint] = Field(default_factory=list)
    payments: list[PaymentSlice] = Field(default_factory=list)
    categories: list[CategorySlice] = Field(default_factory=list)
    employees: list[EmployeeRow] = Field(default_factory=list)
    top_products: list[TopProductRow] = Field(default_factory=list)


class DashboardResponse(BaseModel):
    """Bosh ekrandagi qisqa jamlanma."""

    today_revenue: Decimal = Decimal("0")
    today_receipts: int = 0
    today_profit: Optional[Decimal] = None
    # Kechagi shu paytgacha bo'lgan tushum — solishtirish uchun.
    yesterday_revenue: Decimal = Decimal("0")

    debt_total: Decimal = Decimal("0")
    supplier_debt_total: Decimal = Decimal("0")
    low_stock_count: int = 0
    out_of_stock_count: int = 0
    new_orders: int = 0
    unread_notifications: int = 0

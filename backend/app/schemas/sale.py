"""Chek, savat va nasiya sxemalari."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, Field, model_validator

PAYMENT_TYPES = ("cash", "card", "transfer", "debt", "mixed")


class SaleItemIn(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0)
    # Kassir narxni o'zgartirgan bo'lsa — shu yerda. Bo'sh bo'lsa
    # katalogdagi narx olinadi (miqdorga qarab ulgurji ham bo'lishi
    # mumkin). Narxni mijoz tomonidan yuborilishiga ishonmaslik uchun
    # server uni `can_change_price` ruxsati bilan tekshiradi.
    price: Optional[Decimal] = Field(default=None, ge=0)
    discount: Decimal = Field(default=Decimal("0"), ge=0)


class SaleCreate(BaseModel):
    """
    Yangi chek.

    Server summalarni QAYTA HISOBLAYDI — mijozdan kelgan `total` ga
    ishonilmaydi. Kassa hisoblab yuborgan qiymat faqat solishtirish
    uchun kerak bo'lishi mumkin, lekin bazaga serverning hisobi tushadi.
    """

    items: list[SaleItemIn] = Field(min_length=1)
    payment_type: str = Field(pattern="^(cash|card|transfer|debt|mixed)$")

    # Aralash to'lovda har bir usul bo'yicha summa.
    paid_cash: Decimal = Field(default=Decimal("0"), ge=0)
    paid_card: Decimal = Field(default=Decimal("0"), ge=0)
    paid_transfer: Decimal = Field(default=Decimal("0"), ge=0)
    # Kassirga berilgan naqd — qaytimni hisoblash uchun.
    cash_received: Decimal = Field(default=Decimal("0"), ge=0)

    # Butun chekka beriladigan chegirma (satr chegirmalaridan tashqari).
    discount: Decimal = Field(default=Decimal("0"), ge=0)
    # Foizli chegirma — summa emas, foiz kiritilganda.
    discount_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)

    customer_id: Optional[int] = None
    debt_due_date: Optional[datetime] = None
    note: Optional[str] = None

    # Idempotentlik kaliti. Kassa har bir savat uchun bir marta
    # generatsiya qiladi va qayta yuborishda o'zgartirmaydi — shu tufayli
    # tarmoq uzilganda ikkinchi chek yaratilmaydi.
    client_tx_id: Optional[str] = Field(default=None, max_length=64)

    # Kutib turgan savatdan sotilyapti — yakunlangach o'sha savat
    # o'chiriladi.
    held_cart_id: Optional[int] = None

    @model_validator(mode="after")
    def _check_debt(self):
        if self.payment_type == "debt" and self.customer_id is None:
            raise ValueError("Nasiya savdo uchun mijoz tanlanishi shart")
        if self.discount > 0 and self.discount_percent > 0:
            raise ValueError(
                "Chegirmani summa yoki foizda bering — ikkalasini birga emas"
            )
        return self


class SaleItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    product_name: str
    barcode: Optional[str] = None
    unit: str
    qty: Decimal
    catalog_price: Decimal
    price: Decimal
    discount: Decimal
    total: Decimal
    # Ruxsatga qarab yashiriladi.
    cost_price: Optional[Decimal] = None
    returned_qty: Decimal

    model_config = {"from_attributes": True}


class SaleOut(BaseModel):
    id: int
    receipt_no: int
    created_at: datetime

    seller_id: Optional[int] = None
    seller_name: Optional[str] = None
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None

    subtotal: Decimal
    discount_total: Decimal
    total: Decimal

    payment_type: str
    paid_cash: Decimal
    paid_card: Decimal
    paid_transfer: Decimal
    cash_received: Decimal
    change_given: Decimal

    debt_amount: Decimal
    debt_remaining: Decimal
    debt_due_date: Optional[datetime] = None

    # `can_view_profit` ruxsatisiz NULL.
    cost_total: Optional[Decimal] = None
    profit_total: Optional[Decimal] = None

    is_canceled: bool
    canceled_at: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    note: Optional[str] = None

    items: list[SaleItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class SaleBrief(BaseModel):
    """Savdo tarixi ro'yxati uchun — satrlarsiz."""

    id: int
    receipt_no: int
    created_at: datetime
    seller_name: Optional[str] = None
    customer_name: Optional[str] = None
    total: Decimal
    payment_type: str
    debt_remaining: Decimal
    profit_total: Optional[Decimal] = None
    is_canceled: bool
    item_count: int = 0

    model_config = {"from_attributes": True}


class SaleCancel(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


# --- Nasiya -------------------------------------------------------------------
class DebtPaymentCreate(BaseModel):
    sale_id: int
    amount: Decimal = Field(gt=0)
    payment_type: str = Field(default="cash", pattern="^(cash|card|transfer)$")
    note: Optional[str] = None


class DebtPaymentOut(BaseModel):
    id: int
    sale_id: int
    customer_id: Optional[int] = None
    amount: Decimal
    payment_type: str
    note: Optional[str] = None
    created_at: datetime
    received_by_name: Optional[str] = None

    model_config = {"from_attributes": True}


class ManualDebtCreate(BaseModel):
    """
    Qo'lda qarz yozish.

    Chek tuzilmagan, lekin qarz bor: eski daftardan ko'chirilgan yoki
    kassa ishlamay turganda berilgan tovar. Ichkarida baribir chek
    yaratiladi (satrsiz), shunda qarz bilan ishlash mantiqi bitta bo'ladi.
    """

    customer_id: int
    amount: Decimal = Field(gt=0)
    note: Optional[str] = Field(default=None, max_length=300)
    due_date: Optional[datetime] = None


class DebtSummary(BaseModel):
    """Mijoz bo'yicha jamlangan qarz — "Qarzlar" ekrani uchun."""

    customer_id: int
    customer_name: str
    customer_phone: Optional[str] = None
    debt_total: Decimal
    # Muddati o'tgan qarz — ro'yxatda qizil bilan ajratiladi.
    overdue_total: Decimal = Decimal("0")
    sale_count: int = 0
    oldest_debt_at: Optional[datetime] = None


# --- Kutib turgan savat -------------------------------------------------------
class HeldCartCreate(BaseModel):
    label: Optional[str] = Field(default=None, max_length=120)
    customer_id: Optional[int] = None
    items: list[dict[str, Any]] = Field(min_length=1)
    total: Decimal = Field(default=Decimal("0"), ge=0)


class HeldCartOut(BaseModel):
    id: int
    label: Optional[str] = None
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    items: list[dict[str, Any]]
    total: Decimal
    created_at: datetime
    created_by_name: Optional[str] = None

    model_config = {"from_attributes": True}

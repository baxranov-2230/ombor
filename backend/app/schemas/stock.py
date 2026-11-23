"""Ombor hujjatlari sxemalari: kirim, hisobdan chiqarish, audit."""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, model_validator


# --- Kirim --------------------------------------------------------------------
class StockInItemIn(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0)
    cost_price: Decimal = Field(ge=0)
    # Kirim bilan birga sotuv narxini ham yangilash. Bo'sh bo'lsa
    # tovarning narxi o'zgarmaydi.
    new_sale_price: Optional[Decimal] = Field(default=None, ge=0)
    expires_at: Optional[date] = None


class StockInCreate(BaseModel):
    supplier_id: Optional[int] = None
    invoice_no: Optional[str] = Field(default=None, max_length=64)
    doc_date: Optional[datetime] = None
    items: list[StockInItemIn] = Field(min_length=1)
    # Darhol to'langan summa. Qolgani yetkazib beruvchiga qarz bo'ladi.
    paid_amount: Decimal = Field(default=Decimal("0"), ge=0)
    due_date: Optional[date] = None
    note: Optional[str] = None

    @model_validator(mode="after")
    def _check_debt_supplier(self):
        """
        Qarz qolsa, yetkazib beruvchi ko'rsatilishi shart.

        Aks holda qarz "hech kimga" yozilib qolardi va uni keyin
        to'lash mumkin bo'lmasdi.
        """
        total = sum(i.qty * i.cost_price for i in self.items)
        if self.paid_amount < total and self.supplier_id is None:
            raise ValueError(
                "To'liq to'lanmagan kirim uchun yetkazib beruvchi tanlanishi shart"
            )
        return self


class StockInItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    product_name: str
    qty: Decimal
    cost_price: Decimal
    new_sale_price: Optional[Decimal] = None
    total: Decimal
    returned_qty: Decimal
    expires_at: Optional[date] = None

    model_config = {"from_attributes": True}


class StockInOut(BaseModel):
    id: int
    doc_no: int
    invoice_no: Optional[str] = None
    doc_date: Optional[datetime] = None
    created_at: datetime

    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None
    created_by_name: Optional[str] = None

    total: Decimal
    paid_amount: Decimal
    debt_remaining: Decimal
    due_date: Optional[date] = None
    note: Optional[str] = None
    is_canceled: bool

    items: list[StockInItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class StockInBrief(BaseModel):
    id: int
    doc_no: int
    created_at: datetime
    supplier_name: Optional[str] = None
    total: Decimal
    debt_remaining: Decimal
    item_count: int = 0
    is_canceled: bool

    model_config = {"from_attributes": True}


# --- Hisobdan chiqarish -------------------------------------------------------
class WriteOffItemIn(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0)


class WriteOffCreate(BaseModel):
    reason: str = Field(
        default="other", pattern="^(damaged|expired|lost|theft|personal|other)$"
    )
    items: list[WriteOffItemIn] = Field(min_length=1)
    note: Optional[str] = None


class WriteOffItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    product_name: str
    qty: Decimal
    cost_price: Decimal
    total_cost: Decimal

    model_config = {"from_attributes": True}


class WriteOffOut(BaseModel):
    id: int
    doc_no: int
    created_at: datetime
    created_by_name: Optional[str] = None
    reason: str
    note: Optional[str] = None
    total_cost: Decimal
    is_canceled: bool
    items: list[WriteOffItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


# --- Audit --------------------------------------------------------------------
class AuditItemIn(BaseModel):
    product_id: int
    # Sanab chiqilgan haqiqiy miqdor. `expected_qty` ni server o'zi
    # qo'yadi — mijozdan kelgan "hisobdagi qoldiq" ga ishonib bo'lmaydi.
    actual_qty: Decimal = Field(ge=0)


class AuditCreate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    items: list[AuditItemIn] = Field(min_length=1)
    note: Optional[str] = None
    # Darhol qo'llansinmi. False bo'lsa hujjat qoralama bo'lib qoladi va
    # qoldiqlarga tegmaydi — uzoq sanashni bo'lib-bo'lib kiritish uchun.
    apply_now: bool = False


class AuditItemUpdate(BaseModel):
    items: list[AuditItemIn] = Field(min_length=1)


class AuditItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    product_name: str
    expected_qty: Decimal
    actual_qty: Decimal
    diff_qty: Decimal
    cost_price: Decimal

    model_config = {"from_attributes": True}


class AuditOut(BaseModel):
    id: int
    doc_no: int
    title: Optional[str] = None
    created_at: datetime
    created_by_name: Optional[str] = None
    note: Optional[str] = None

    shortage_total: Decimal
    surplus_total: Decimal
    is_applied: bool
    applied_at: Optional[datetime] = None
    is_canceled: bool

    items: list[AuditItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class DocCancel(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)

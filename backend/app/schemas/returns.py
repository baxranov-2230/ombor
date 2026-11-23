"""Qaytarish sxemalari — xaridordan va yetkazib beruvchiga."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


# --- Xaridordan qaytarish -----------------------------------------------------
class SaleReturnItemIn(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0)
    # Chek bo'yicha qaytarishda — qaysi satrdan. Shu tufayli narx
    # sotilgan narxda olinadi va bir tovarni ikki marta qaytarib
    # olishning oldi olinadi.
    sale_item_id: Optional[int] = None
    # Cheksiz qaytarishda narx ko'rsatiladi.
    price: Optional[Decimal] = Field(default=None, ge=0)


class SaleReturnCreate(BaseModel):
    sale_id: Optional[int] = None
    customer_id: Optional[int] = None
    items: list[SaleReturnItemIn] = Field(min_length=1)
    refund_type: str = Field(default="cash", pattern="^(cash|card|transfer|debt)$")
    # Tovar sotuvga yaroqli bo'lsa qoldiqqa qaytadi.
    restock: bool = True
    reason: Optional[str] = Field(default=None, max_length=300)
    note: Optional[str] = None


class SaleReturnItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    product_name: str
    qty: Decimal
    price: Decimal
    total: Decimal

    model_config = {"from_attributes": True}


class SaleReturnOut(BaseModel):
    id: int
    doc_no: int
    created_at: datetime
    sale_id: Optional[int] = None
    sale_receipt_no: Optional[int] = None
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    created_by_name: Optional[str] = None

    total: Decimal
    refund_type: str
    restock: bool
    reason: Optional[str] = None
    note: Optional[str] = None
    is_canceled: bool

    items: list[SaleReturnItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


# --- Yetkazib beruvchiga qaytarish --------------------------------------------
class SupplierReturnItemIn(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0)
    cost_price: Optional[Decimal] = Field(default=None, ge=0)
    stock_in_item_id: Optional[int] = None


class SupplierReturnCreate(BaseModel):
    supplier_id: int
    stock_in_id: Optional[int] = None
    items: list[SupplierReturnItemIn] = Field(min_length=1)
    # "debt" — qarz kamayadi; "cash" — yetkazib beruvchi pulni qaytardi.
    settle_type: str = Field(default="debt", pattern="^(debt|cash)$")
    reason: Optional[str] = Field(default=None, max_length=300)
    note: Optional[str] = None


class SupplierReturnItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    product_name: str
    qty: Decimal
    cost_price: Decimal
    total: Decimal

    model_config = {"from_attributes": True}


class SupplierReturnOut(BaseModel):
    id: int
    doc_no: int
    created_at: datetime
    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None
    stock_in_id: Optional[int] = None
    created_by_name: Optional[str] = None

    total: Decimal
    settle_type: str
    reason: Optional[str] = None
    note: Optional[str] = None
    is_canceled: bool

    items: list[SupplierReturnItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


# --- Yetkazib beruvchiga to'lov -----------------------------------------------
class SupplierPaymentCreate(BaseModel):
    supplier_id: int
    amount: Decimal = Field(gt=0)
    # Aniq kirim hujjati ko'rsatilmasa, eng eski qarzlardan boshlab
    # yopiladi (FIFO).
    stock_in_id: Optional[int] = None
    payment_type: str = Field(default="cash", pattern="^(cash|card|transfer)$")
    note: Optional[str] = None


class SupplierPaymentOut(BaseModel):
    id: int
    supplier_id: int
    supplier_name: Optional[str] = None
    stock_in_id: Optional[int] = None
    stock_in_doc_no: Optional[int] = None
    amount: Decimal
    payment_type: str
    note: Optional[str] = None
    created_at: datetime
    created_by_name: Optional[str] = None
    is_canceled: bool

    model_config = {"from_attributes": True}

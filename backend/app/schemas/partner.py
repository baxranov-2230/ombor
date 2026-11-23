"""Mijoz va yetkazib beruvchi sxemalari."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class CustomerBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = Field(default=None, max_length=300)
    note: Optional[str] = None
    credit_limit: Decimal = Field(default=Decimal("0"), ge=0)
    is_active: bool = True


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = Field(default=None, max_length=300)
    note: Optional[str] = None
    credit_limit: Optional[Decimal] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class CustomerOut(CustomerBase):
    id: int
    debt_total: Decimal
    # Statistika: mijoz qancha xarid qilgan. Kartochka ochilganda kerak.
    total_purchases: Optional[Decimal] = None
    purchase_count: Optional[int] = None
    last_purchase_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SupplierBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = Field(default=None, max_length=300)
    note: Optional[str] = None


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = Field(default=None, max_length=300)
    note: Optional[str] = None
    is_archived: Optional[bool] = None


class SupplierOut(SupplierBase):
    id: int
    debt_total: Decimal
    is_archived: bool
    # Kartochka uchun jamlanma.
    purchase_total: Optional[Decimal] = None
    purchase_count: Optional[int] = None
    return_total: Optional[Decimal] = None
    last_purchase_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}

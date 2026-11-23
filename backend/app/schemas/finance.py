"""Xarajat sxemalari."""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class ExpenseCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    color: Optional[str] = Field(default=None, max_length=16)


class ExpenseCategoryOut(BaseModel):
    id: int
    name: str
    color: Optional[str] = None
    is_active: bool
    # Joriy oydagi summa — ro'yxatda darhol ko'rinsin.
    month_total: Decimal = Decimal("0")

    model_config = {"from_attributes": True}


class ExpenseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0)
    category_id: Optional[int] = None
    # Bo'sh bo'lsa bugungi sana qo'yiladi.
    spent_on: Optional[date] = None
    payment_type: str = Field(default="cash", pattern="^(cash|card|transfer)$")
    note: Optional[str] = None


class ExpenseUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    amount: Optional[Decimal] = Field(default=None, gt=0)
    category_id: Optional[int] = None
    spent_on: Optional[date] = None
    payment_type: Optional[str] = Field(default=None, pattern="^(cash|card|transfer)$")
    note: Optional[str] = None


class ExpenseOut(BaseModel):
    id: int
    title: str
    amount: Decimal
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    spent_on: date
    payment_type: str
    note: Optional[str] = None
    created_by_name: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}

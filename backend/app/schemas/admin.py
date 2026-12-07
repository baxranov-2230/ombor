"""Asosiy admin: do'konlar va to'lovlarni boshqarish sxemalari."""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.store_types import STORE_TYPE_CODES


def _check_type(v: Optional[str]) -> Optional[str]:
    if v is not None and v not in STORE_TYPE_CODES:
        raise ValueError("Noma'lum do'kon turi")
    return v


# --- Do'kon turlari -----------------------------------------------------------
class StoreTypeUnit(BaseModel):
    code: str
    label_uz: str
    label_ru: str
    fractional: bool


class StoreTypeCategory(BaseModel):
    name: str
    color: str


class StoreTypeOut(BaseModel):
    code: str
    label_uz: str
    label_ru: str
    icon: str
    color: str
    categories: list[StoreTypeCategory]
    units: list[StoreTypeUnit]


# --- Do'konlar ----------------------------------------------------------------
class StoreCreate(BaseModel):
    """Do'kon va uning egasi — bitta so'rovda."""

    name: str = Field(min_length=2, max_length=200)
    store_type: str
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = Field(default=None, max_length=300)
    currency: str = Field(default="UZS", max_length=8)
    # Turga mos boshlang'ich kategoriyalar yozilsinmi.
    with_categories: bool = True
    # Sinov muddati (kun). 0 — sinovsiz: do'kon to'lov belgilanguncha
    # bepul tarifda turadi.
    trial_days: int = Field(default=14, ge=0, le=365)

    owner_full_name: str = Field(min_length=2, max_length=200)
    owner_email: EmailStr
    owner_password: str = Field(min_length=6, max_length=128)
    owner_phone: Optional[str] = Field(default=None, max_length=32)

    @field_validator("store_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        return _check_type(v)

    @field_validator("owner_email")
    @classmethod
    def _lower_email(cls, v: str) -> str:
        return v.lower().strip()


class StoreUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    store_type: Optional[str] = None
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = Field(default=None, max_length=300)
    is_active: Optional[bool] = None
    # Tur o'zgarganda yangi turning yetishmagan kategoriyalari qo'shilsinmi.
    add_type_categories: bool = True
    # Egasi parolni unutsa — admin yangisini o'rnatadi.
    owner_password: Optional[str] = Field(default=None, min_length=6, max_length=128)

    @field_validator("store_type")
    @classmethod
    def _valid_type(cls, v: Optional[str]) -> Optional[str]:
        return _check_type(v)


class StoreAdminOut(BaseModel):
    id: int
    name: str
    store_type: str
    store_type_label: str
    phone: Optional[str] = None
    address: Optional[str] = None
    currency: str
    is_active: bool
    created_at: datetime

    # --- Tarif ---
    plan: str
    plan_expires_at: Optional[date] = None
    # "premium" | "trial" | "expired" | "free" — ro'yxatdagi belgi uchun.
    plan_status: str
    days_left: Optional[int] = None
    paid_total: Decimal = Decimal("0")
    last_paid_at: Optional[datetime] = None

    owner_id: Optional[int] = None
    owner_full_name: Optional[str] = None
    owner_email: Optional[str] = None
    owner_phone: Optional[str] = None

    category_count: int = 0
    product_count: int = 0
    worker_count: int = 0


# --- To'lovlar ----------------------------------------------------------------
class PaymentCreate(BaseModel):
    months: int = Field(ge=1, le=36)
    amount: Decimal = Field(ge=0)
    # To'lov usuli yoki izoh: "Naqd", "Click", "Payme", "O'tkazma ..."
    payment_ref: Optional[str] = Field(default=None, max_length=128)


class PaymentOut(BaseModel):
    id: int
    store_id: int
    store_name: str
    plan: str
    months: int
    amount: Decimal
    currency: str
    starts_at: date
    ends_at: date
    status: str
    payment_ref: Optional[str] = None
    paid_at: Optional[datetime] = None
    created_at: datetime


class AdminSummary(BaseModel):
    stores_total: int
    stores_active: int
    stores_blocked: int
    premium: int
    trial: int
    expired: int
    free: int
    # Shu oyda va jami tushgan to'lovlar.
    revenue_month: Decimal
    revenue_total: Decimal
    premium_monthly_price: int

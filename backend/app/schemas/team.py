"""Xodimlar, qurilmalar va do'kon sozlamalari sxemalari."""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# --- Xodim --------------------------------------------------------------------
class WorkerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    role_title: Optional[str] = Field(default=None, max_length=64)
    # Bo'sh qoldirilsa, `default_permissions()` dan olinadi.
    permissions: Optional[dict[str, bool]] = None
    device_limit: int = Field(default=1, ge=1, le=10)
    language: str = Field(default="uz", pattern="^(uz|ru)$")


class WorkerUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    role_title: Optional[str] = Field(default=None, max_length=64)
    permissions: Optional[dict[str, bool]] = None
    device_limit: Optional[int] = Field(default=None, ge=1, le=10)
    is_active: Optional[bool] = None


class WorkerOut(BaseModel):
    id: int
    full_name: str
    phone: Optional[str] = None
    role_title: Optional[str] = None
    permissions: dict[str, bool] = Field(default_factory=dict)
    device_limit: int
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime

    # Kalit ro'yxatda TO'LIQ ko'rsatilmaydi — faqat oxirgi 4 belgi
    # ("···7WHN"). To'liq kalit bir marta, yaratilganda beriladi.
    # Sabab: ekranda ochiq turgan kalitni yonidagi odam ham o'qiy oladi.
    access_key_hint: Optional[str] = None
    device_count: int = 0

    model_config = {"from_attributes": True}


class WorkerKeyOut(BaseModel):
    """Kalit yaratilganda yoki qayta chiqarilganda — bir martalik ko'rsatish."""

    worker_id: int
    full_name: str
    access_key: str


# --- Qurilma ------------------------------------------------------------------
class DeviceOut(BaseModel):
    id: int
    device_uid: str
    label: Optional[str] = None
    user_agent: Optional[str] = None
    last_ip: Optional[str] = None
    last_seen_at: Optional[datetime] = None
    created_at: datetime
    # Shu so'rov aynan mana shu qurilmadan kelayaptimi — foydalanuvchi
    # o'zi o'tirgan qurilmani xato o'chirmasligi uchun.
    is_current: bool = False

    model_config = {"from_attributes": True}


# --- Do'kon sozlamalari -------------------------------------------------------
class StoreUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = Field(default=None, max_length=300)

    receipt_header: Optional[str] = None
    receipt_footer: Optional[str] = None

    currency: Optional[str] = Field(default=None, max_length=8)
    language: Optional[str] = Field(default=None, pattern="^(uz|ru)$")
    timezone: Optional[str] = Field(default=None, max_length=64)

    allow_negative_stock: Optional[bool] = None
    low_stock_threshold: Optional[Decimal] = Field(default=None, ge=0)


class ShopSettingsUpdate(BaseModel):
    """Onlayn do'kon sozlamalari."""

    shop_enabled: Optional[bool] = None
    shop_slug: Optional[str] = Field(default=None, max_length=64, pattern="^[a-z0-9-]*$")
    shop_about: Optional[str] = None
    shop_lat: Optional[Decimal] = Field(default=None, ge=-90, le=90)
    shop_lon: Optional[Decimal] = Field(default=None, ge=-180, le=180)
    shop_delivery_fee: Optional[Decimal] = Field(default=None, ge=0)
    shop_min_order: Optional[Decimal] = Field(default=None, ge=0)


class StoreOut(BaseModel):
    id: int
    name: str
    phone: Optional[str] = None
    address: Optional[str] = None

    receipt_header: Optional[str] = None
    receipt_footer: Optional[str] = None
    logo_path: Optional[str] = None

    currency: str
    language: str
    timezone: str

    allow_negative_stock: bool
    low_stock_threshold: Decimal
    receipt_counter: int

    shop_enabled: bool
    shop_slug: Optional[str] = None
    shop_about: Optional[str] = None
    shop_lat: Optional[Decimal] = None
    shop_lon: Optional[Decimal] = None
    shop_delivery_fee: Decimal
    shop_min_order: Decimal

    plan: str
    plan_expires_at: Optional[date] = None
    is_premium: bool
    referral_code: Optional[str] = None

    created_at: datetime

    model_config = {"from_attributes": True}


class ProfileUpdate(BaseModel):
    """O'z profilini tahrirlash."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    language: Optional[str] = Field(default=None, pattern="^(uz|ru)$")
    theme: Optional[str] = Field(default=None, pattern="^(dark|light|midnight)$")


class OwnerEmailChange(BaseModel):
    """
    Do'kon egasining emailini almashtirish.

    Joriy parol so'raladi: email — hisobga kirish yo'li, va uni
    o'zgartirish parolni tiklash orqali hisobni egallab olish
    imkonini bermasligi kerak.
    """

    new_email: EmailStr
    current_password: str


class PermissionInfo(BaseModel):
    """Frontend xodim formasini shu ro'yxat bo'yicha chizadi."""

    code: str
    label_uz: str
    label_ru: str
    group: str
    default: bool

"""Kirish, ro'yxatdan o'tish va parol tiklash sxemalari."""

from datetime import date
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import normalize_access_key


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    # Refresh token javob tanasida QAYTMAYDI — u httpOnly cookie'da
    # yuboriladi, shunda uni JavaScript o'qiy olmaydi va XSS orqali
    # o'g'irlab bo'lmaydi.


class TokenPayload(BaseModel):
    sub: Optional[str] = None
    store_id: Optional[int] = None
    is_owner: bool = False
    type: Optional[str] = None
    jti: Optional[str] = None


class LoginRequest(BaseModel):
    """Do'kon egasining kirishi."""

    email: EmailStr
    password: str = Field(min_length=1)
    # Brauzer o'zi generatsiya qilgan qurilma identifikatori.
    device_uid: Optional[str] = Field(default=None, max_length=128)
    device_label: Optional[str] = Field(default=None, max_length=120)


class KeyLoginRequest(BaseModel):
    """Xodimning kalit bilan kirishi."""

    access_key: str = Field(min_length=4, max_length=40)
    device_uid: str = Field(min_length=4, max_length=128)
    device_label: Optional[str] = Field(default=None, max_length=120)

    @field_validator("access_key")
    @classmethod
    def _normalize(cls, v: str) -> str:
        # Odam kalitni chiziqchasiz yoki kichik harfda kiritishi mumkin.
        return normalize_access_key(v)


class RegisterRequest(BaseModel):
    """Yangi do'kon ochish."""

    full_name: str = Field(min_length=2, max_length=200)
    store_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=32)
    # Hamkor kodi — ixtiyoriy.
    referral_code: Optional[str] = Field(default=None, max_length=32)


class OtpVerifyRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=4, max_length=8)


class OtpResendRequest(BaseModel):
    email: EmailStr
    purpose: str = Field(default="verify", pattern="^(verify|reset)$")


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Kod tasdiqlangach olingan token bilan yangi parol o'rnatish."""

    reset_token: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)


class PasswordChangeRequest(BaseModel):
    """Tizim ichida parol almashtirish."""

    current_password: str
    new_password: str = Field(min_length=6, max_length=128)


class OtpIssued(BaseModel):
    """
    Kod yuborildi degan javob.

    `resend_after` — necha sekunddan keyin yangi kod so'rash mumkin.
    Frontend shu bo'yicha "Qayta yuborish" tugmasida sanoq ko'rsatadi.
    """

    detail: str
    resend_after: int


class ResetTokenResponse(BaseModel):
    reset_token: str


class CurrentUser(BaseModel):
    """`/auth/me` javobi — kassa ishga tushganda kerak bo'lgan hamma narsa."""

    id: int
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    is_owner: bool
    # Asosiy admin — quyi do'konlarni yaratadi va boshqaradi.
    is_superadmin: bool = False
    role_title: Optional[str] = None
    language: str
    theme: str
    # Egada bo'sh lug'at qaytadi: unga ruxsat tekshirilmaydi, frontend
    # `is_owner` bo'yicha hammasini ochadi.
    permissions: dict[str, bool] = Field(default_factory=dict)

    store: "StoreBrief"

    model_config = {"from_attributes": True}


class StoreBrief(BaseModel):
    """Kassa ekranida doim kerak bo'ladigan do'kon ma'lumotlari."""

    id: int
    name: str
    currency: str
    language: str
    timezone: str
    allow_negative_stock: bool
    low_stock_threshold: float
    plan: str
    plan_expires_at: Optional[date] = None
    is_premium: bool
    shop_enabled: bool
    # Do'kon turi va unga mos o'lchov birliklari — tovar formasi shu
    # ro'yxatdan tanlaydi.
    store_type: str = "general"
    store_type_label: Optional[str] = None
    parent_id: Optional[int] = None
    units: list["UnitOut"] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class UnitOut(BaseModel):
    code: str
    label_uz: str
    label_ru: str
    fractional: bool = False


StoreBrief.model_rebuild()
CurrentUser.model_rebuild()

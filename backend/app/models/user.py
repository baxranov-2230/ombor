"""Foydalanuvchilar: do'kon egasi va yollangan xodimlar."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.store import Store


class User(Base, TimestampMixin):
    """
    Do'kon egasi yoki xodim — bitta jadvalda.

    Nega ajratilmagan: ikkalasi ham tizimga kiradi, chek yozadi va
    hisobotlarda "kim sotdi" ustunida chiqadi. Farqi ikkita bayroqda —
    `is_owner` va kirish usulida (ega email/parol bilan, xodim kalit
    bilan). Alohida jadval bo'lsa, har bir hujjatda ikkita ixtiyoriy
    tashqi kalit turishi kerak bo'lardi.
    """

    __tablename__ = "users"
    __table_args__ = (
        # Bitta email butun tizimda yagona — ega shu email bilan kiradi.
        # Xodimda email bo'lmasligi mumkin (NULL'lar unique'ga xalaqit
        # bermaydi).
        UniqueConstraint("email", name="uq_users_email"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )

    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32))

    # --- Kirish ---
    # Ega uchun: email + parol. Xodimda ikkalasi ham bo'sh bo'lishi mumkin.
    email: Mapped[Optional[str]] = mapped_column(String(255), index=True)
    hashed_password: Mapped[Optional[str]] = mapped_column(String(255))
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Xodim uchun: kirish kaliti (OX-XXXX-XXXX-XXXX-XXXX).
    access_key: Mapped[Optional[str]] = mapped_column(String(32), unique=True, index=True)

    is_owner: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Asosiy admin: quyi do'konlarni yaratadi va boshqaradi. O'z do'koni
    # (asosiy do'kon) ham bor — u yerda oddiy ega kabi ishlaydi.
    is_superadmin: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # --- Ruxsatlar ---
    # `{"can_sell": true, "can_change_price": false, ...}`. Egada o'qilmaydi.
    # JSONB — chunki qidiruv shart emas, lekin butun to'plamni bitta
    # so'rovda olib kelish kerak; alohida jadval har bir kirishda 27 ta
    # qator o'qishni anglatardi.
    permissions: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, nullable=False
    )

    # Lavozim nomi — faqat ko'rsatish uchun ("Kassir", "Sotuvchi").
    role_title: Mapped[Optional[str]] = mapped_column(String(64))

    # Xodim bir vaqtda nechta qurilmadan kira oladi. Kalit qo'ldan-qo'lga
    # o'tib ketmasligi uchun standart — bitta.
    device_limit: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    language: Mapped[str] = mapped_column(String(8), default="uz", nullable=False)
    # "dark" | "light" | "midnight" — interfeys mavzusi.
    theme: Mapped[str] = mapped_column(String(16), default="dark", nullable=False)

    store: Mapped["Store"] = relationship("Store", back_populates="users")
    devices: Mapped[List["Device"]] = relationship(
        "Device", back_populates="user", cascade="all, delete-orphan"
    )

    @property
    def display_name(self) -> str:
        return self.full_name or self.email or f"#{self.id}"


class Device(Base, TimestampMixin):
    """
    Xodim kirgan qurilma.

    Kalit qurilmaga bog'lanadi: bir marta kiritilgach, o'sha brauzerdan
    qayta kirish mumkin, boshqasidan esa — faqat `device_limit` ruxsat
    bersa. Shu tufayli kalitni ishdan bo'shagan xodim uyidan ishlatib
    yubora olmaydi: ega qurilmani ro'yxatdan o'chiradi.
    """

    __tablename__ = "devices"
    __table_args__ = (
        UniqueConstraint("user_id", "device_uid", name="uq_device_user_uid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # Brauzer/ilova o'zi generatsiya qilib, localStorage'da saqlaydigan id.
    device_uid: Mapped[str] = mapped_column(String(128), nullable=False)
    # Odam tanishi uchun: "Chrome · Windows", "iPhone".
    label: Mapped[Optional[str]] = mapped_column(String(120))
    user_agent: Mapped[Optional[str]] = mapped_column(String(400))
    last_ip: Mapped[Optional[str]] = mapped_column(String(64))
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship("User", back_populates="devices")


class RefreshToken(Base, TimestampMixin):
    """
    Amal qilayotgan refresh tokenlar.

    JWT'ni bekor qilib bo'lmaydi, shuning uchun ro'yxat bazada turadi:
    chiqishda yozuv o'chadi va token darhol kuchini yo'qotadi. Har bir
    yangilashda eski yozuv o'chib, yangisi yoziladi (rotation) — o'g'irlangan
    token bir martadan ortiq ishlamaydi.
    """

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # JWT ichidagi `jti`.
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    device_uid: Mapped[Optional[str]] = mapped_column(String(128))

    user: Mapped["User"] = relationship("User")


class OtpCode(Base, TimestampMixin):
    """
    Emailga yuborilgan bir martalik kod.

    Ikki holatda ishlatiladi: ro'yxatdan o'tishda emailni tasdiqlash
    (`purpose="verify"`) va parolni tiklash (`purpose="reset"`).

    Kod ochiq saqlanadi (hash emas): u 6 xonali va 15 daqiqa yashaydi,
    hash bu yerda himoya bermaydi — urinishlar soni beradi
    (`attempts` va `OTP_MAX_ATTEMPTS`).
    """

    __tablename__ = "otp_codes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(8), nullable=False)
    # "verify" | "reset"
    purpose: Mapped[str] = mapped_column(String(16), nullable=False)

    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    # Parol tiklashda: kod tasdiqlangach shu token beriladi va yangi
    # parol aynan shu token bilan o'rnatiladi. Kodning o'zini ikkinchi
    # marta yubormaslik uchun.
    reset_token: Mapped[Optional[str]] = mapped_column(String(128), index=True)

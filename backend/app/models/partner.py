"""Kontragentlar: mijozlar va yetkazib beruvchilar."""

from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.store import Store


class Customer(Base, TimestampMixin):
    """
    Mijoz.

    Asosan nasiya savdo uchun kerak: qarz kimga yozilgani ma'lum bo'lishi
    shart. Naqd savdoda mijoz ko'rsatilmaydi — kassada har bir xaridorni
    ro'yxatga olish savdo tezligini o'ldiradi.
    """

    __tablename__ = "customers"
    __table_args__ = (
        Index("ix_customer_store_name", "store_id", "name"),
        Index("ix_customer_store_phone", "store_id", "phone"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32))
    address: Mapped[Optional[str]] = mapped_column(String(300))
    note: Mapped[Optional[str]] = mapped_column(Text)

    # Nasiya chegarasi. 0 — cheklanmagan. Kassa qarz shu summadan oshib
    # ketsa ogohlantiradi.
    credit_limit: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    # Joriy qarz — o'qish uchun keshlangan qiymat. Haqiqiy manba
    # `sales.debt_remaining` yig'indisi; bu ustun mijozlar ro'yxatini
    # har bir qator uchun alohida so'rovsiz chizish uchun yuritiladi va
    # har bir nasiya/to'lov amalida yangilanadi.
    debt_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    store: Mapped["Store"] = relationship("Store")


class Supplier(Base, TimestampMixin):
    """
    Yetkazib beruvchi.

    Kirim hujjatlari shunga bog'lanadi, va do'konning unga qarzi shu
    yerda yig'iladi: tovar olindi — qarz oshdi, pul berildi — kamaydi.
    """

    __tablename__ = "suppliers"
    __table_args__ = (Index("ix_supplier_store_name", "store_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32))
    address: Mapped[Optional[str]] = mapped_column(String(300))
    note: Mapped[Optional[str]] = mapped_column(Text)

    # Do'konning shu yetkazib beruvchiga qarzi (keshlangan, `Customer.debt_total`
    # bilan bir xil mulohaza bo'yicha).
    debt_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    # Arxivlangan yetkazib beruvchi ro'yxatlarda ko'rinmaydi, lekin
    # hujjatlari joyida qoladi — o'chirish o'rniga aynan shu ishlatiladi.
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    store: Mapped["Store"] = relationship("Store")

"""
Ombor hujjatlari: kirim, hisobdan chiqarish va inventarizatsiya.

Uchalasi bir xil naqsh bo'yicha qurilgan: sarlavha (kim, qachon, jami) +
satrlar (qaysi tovar, qancha). Bitta umumiy jadvalga birlashtirilmagan,
chunki ustunlari jiddiy farq qiladi — kirimda yetkazib beruvchi va
tannarx, hisobdan chiqarishda sabab, auditda esa "hisobda qancha /
aslida qancha" jufti bor.

Umumiy qoida: hujjat O'CHIRILMAYDI, `is_canceled` bilan belgilanadi va
qoldiqlar teskarisiga qaytariladi.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.catalog import Product
    from app.models.partner import Supplier
    from app.models.user import User


# Hisobdan chiqarish sabablari. Kodlar bazada, tarjimasi frontendda —
# hisobot sabab bo'yicha guruhlanadi va erkin matn buni imkonsiz qilardi.
WRITEOFF_REASONS = (
    "damaged",  # Buzilgan / singan
    "expired",  # Muddati o'tgan
    "lost",  # Yo'qolgan
    "theft",  # O'g'irlangan
    "personal",  # Shaxsiy ehtiyojga olingan
    "other",  # Boshqa
)


class StockIn(Base, TimestampMixin):
    """
    Kirim hujjati (partiya).

    Yetkazib beruvchidan tovar kelganda tuziladi: qoldiqlarni oshiradi va
    tovarlarning tannarxini yangilaydi. To'lanmagan bo'lsa — yetkazib
    beruvchi oldida qarz paydo qiladi.
    """

    __tablename__ = "stock_ins"
    __table_args__ = (Index("ix_stockin_store_created", "store_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    supplier_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), index=True
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    # Do'kon ichidagi hujjat raqami.
    doc_no: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Yetkazib beruvchining o'z nakladnoy raqami.
    invoice_no: Mapped[Optional[str]] = mapped_column(String(64))
    doc_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    # Darhol to'langan summa. Qolgani yetkazib beruvchiga qarz.
    paid_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    debt_remaining: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    due_date: Mapped[Optional[date]] = mapped_column(Date)

    note: Mapped[Optional[str]] = mapped_column(Text)

    is_canceled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    canceled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    items: Mapped[List["StockInItem"]] = relationship(
        "StockInItem",
        back_populates="stock_in",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    supplier: Mapped[Optional["Supplier"]] = relationship("Supplier", lazy="selectin")
    created_by: Mapped[Optional["User"]] = relationship("User", lazy="selectin")


class StockInItem(Base):
    """Kirim satri."""

    __tablename__ = "stock_in_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    stock_in_id: Mapped[int] = mapped_column(
        ForeignKey("stock_ins.id", ondelete="CASCADE"), index=True, nullable=False
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )

    product_name: Mapped[str] = mapped_column(String(300), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    # Kelgan narx — tovarning yangi tannarxi shundan hisoblanadi.
    cost_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    # Shu partiya bilan birga sotuv narxi ham o'zgartirilgan bo'lsa.
    new_sale_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    # Yetkazib beruvchiga qaytarilgan miqdor.
    returned_qty: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), default=Decimal("0"), nullable=False
    )
    # Muddati (oziq-ovqat uchun).
    expires_at: Mapped[Optional[date]] = mapped_column(Date)

    stock_in: Mapped["StockIn"] = relationship("StockIn", back_populates="items")
    product: Mapped[Optional["Product"]] = relationship("Product")


class WriteOff(Base, TimestampMixin):
    """
    Hisobdan chiqarish.

    Tovar sotilmadi, lekin omborda ham yo'q: sindi, muddati o'tdi,
    o'g'irlandi. Qoldiqni kamaytiradi va zararni sabab bo'yicha
    hisobotga chiqaradi.
    """

    __tablename__ = "write_offs"
    __table_args__ = (Index("ix_writeoff_store_created", "store_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    doc_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reason: Mapped[str] = mapped_column(String(32), default="other", nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text)

    # Zarar tannarx bo'yicha — hisobdan chiqarilgan tovardan foyda yo'q,
    # faqat u qancha turgani muhim.
    total_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    is_canceled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    canceled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    items: Mapped[List["WriteOffItem"]] = relationship(
        "WriteOffItem",
        back_populates="write_off",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    created_by: Mapped[Optional["User"]] = relationship("User", lazy="selectin")


class WriteOffItem(Base):
    __tablename__ = "write_off_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    write_off_id: Mapped[int] = mapped_column(
        ForeignKey("write_offs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )

    product_name: Mapped[str] = mapped_column(String(300), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    total_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    write_off: Mapped["WriteOff"] = relationship("WriteOff", back_populates="items")
    product: Mapped[Optional["Product"]] = relationship("Product")


class Audit(Base, TimestampMixin):
    """
    Inventarizatsiya.

    Sanab chiqiladi va hisobdagi qoldiq haqiqiysiga tenglashtiriladi.
    Hujjat tasdiqlanmaguncha (`is_applied`) qoldiqlarga tegmaydi:
    sanash bir necha soat davom etishi mumkin va yarim yo'lda savdo
    to'xtab qolmasligi kerak.
    """

    __tablename__ = "audits"
    __table_args__ = (Index("ix_audit_store_created", "store_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    doc_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(200))
    note: Mapped[Optional[str]] = mapped_column(Text)

    # Kamomad va ortiqcha — tannarx bo'yicha, hisobot uchun.
    shortage_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    surplus_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    is_applied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    is_canceled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    items: Mapped[List["AuditItem"]] = relationship(
        "AuditItem",
        back_populates="audit",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    created_by: Mapped[Optional["User"]] = relationship("User", lazy="selectin")


class AuditItem(Base):
    __tablename__ = "audit_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    audit_id: Mapped[int] = mapped_column(
        ForeignKey("audits.id", ondelete="CASCADE"), index=True, nullable=False
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )

    product_name: Mapped[str] = mapped_column(String(300), nullable=False)
    # Hujjat tuzilgan paytdagi hisobdagi qoldiq — sanash tugagach
    # solishtirish uchun "qotirib" qo'yiladi.
    expected_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    actual_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    audit: Mapped["Audit"] = relationship("Audit", back_populates="items")
    product: Mapped[Optional["Product"]] = relationship("Product")

    @property
    def diff_qty(self) -> Decimal:
        """Manfiy — kamomad, musbat — ortiqcha."""
        return self.actual_qty - self.expected_qty

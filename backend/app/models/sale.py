"""Sotuv: chek, chek satrlari, kutib turgan savatlar va nasiya to'lovlari."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.catalog import Product
    from app.models.partner import Customer
    from app.models.user import User


# To'lov turlari. Bitta chek bir necha usulda to'lanishi mumkin
# (aralash to'lov) — shuning uchun summalar chekda alohida ustunlarda,
# bu esa "asosiy" turni bildiradi va ro'yxatlarda belgini tanlaydi.
PAYMENT_CASH = "cash"
PAYMENT_CARD = "card"
PAYMENT_TRANSFER = "transfer"
PAYMENT_DEBT = "debt"
PAYMENT_MIXED = "mixed"


class Sale(Base, TimestampMixin):
    """
    Chek.

    Bekor qilingan chek O'CHIRILMAYDI — `is_canceled` bilan belgilanadi.
    Sabab: hisobotlar va chek raqamlari uzluksiz bo'lishi kerak, "chek
    №41 qayerda?" degan savol javobsiz qolmasligi kerak. Bekor qilinganda
    qoldiqlar qaytariladi va summalar hisobotdan chiqariladi.
    """

    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint("store_id", "receipt_no", name="uq_sale_store_receipt"),
        # Hisobotlar deyarli har doim "do'kon + sana oralig'i" bo'yicha.
        Index("ix_sale_store_created", "store_id", "created_at"),
        # Idempotentlik: kassa uzilib qolgan tarmoqda so'rovni takrorlaydi.
        UniqueConstraint("store_id", "client_tx_id", name="uq_sale_store_client_tx"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # Do'kon ichidagi chek raqami (1, 2, 3...). `Store.receipt_counter` dan.
    receipt_no: Mapped[int] = mapped_column(Integer, nullable=False)

    # Kassa tomonidan generatsiya qilingan bir martalik identifikator.
    # Tarmoq uzilganda kassa javobni ololmaydi va so'rovni qayta yuboradi;
    # shu ustun tufayli ikkinchi chek YARATILMAYDI — server birinchisini
    # qaytaradi. Bunisiz metrodagi bitta savdo ikki marta yozilardi.
    client_tx_id: Mapped[Optional[str]] = mapped_column(String(64), index=True)

    seller_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    customer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), index=True
    )

    # --- Summalar ---
    # Chegirmagacha bo'lgan summa (satrlar yig'indisi).
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    # Umumiy chegirma (satr chegirmalari + chekka berilgan chegirma).
    discount_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    # --- To'lov ---
    payment_type: Mapped[str] = mapped_column(String(16), nullable=False)
    paid_cash: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    paid_card: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    paid_transfer: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    # Kassirga berilgan naqd va qaytim — chekda chop etish uchun.
    cash_received: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    change_given: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    # --- Nasiya ---
    debt_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    # Qarzning qolgan qismi. To'liq to'langanda 0 bo'ladi.
    debt_remaining: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    debt_due_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    # --- Foyda ---
    # Sotuv paytidagi tannarx bo'yicha hisoblanadi va SAQLANADI. Keyin
    # tovarning tannarxi o'zgarsa (yangi kirim keldi), o'tgan oyning
    # foydasi o'zgarib ketmasligi kerak.
    cost_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    profit_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    # --- Holat ---
    is_canceled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    canceled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    canceled_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    cancel_reason: Mapped[Optional[str]] = mapped_column(String(300))

    # Onlayn buyurtmadan yaratilgan chek shu buyurtmaga ishora qiladi.
    order_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL")
    )

    note: Mapped[Optional[str]] = mapped_column(Text)

    items: Mapped[List["SaleItem"]] = relationship(
        "SaleItem",
        back_populates="sale",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    seller: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[seller_id], lazy="selectin"
    )
    customer: Mapped[Optional["Customer"]] = relationship("Customer", lazy="selectin")
    payments: Mapped[List["DebtPayment"]] = relationship(
        "DebtPayment", back_populates="sale", cascade="all, delete-orphan"
    )

    @property
    def is_debt(self) -> bool:
        return self.debt_amount > 0

    @property
    def debt_paid(self) -> Decimal:
        return self.debt_amount - self.debt_remaining


class SaleItem(Base):
    """
    Chek satri.

    Tovar nomi va narxi satrga KO'CHIRIB yoziladi. Tovar keyin
    o'chirilishi yoki qayta nomlanishi mumkin, chek esa qanday sotilgan
    bo'lsa shundayligicha qolishi kerak — yarim yil oldingi chekni
    ochganda "o'chirilgan tovar" ko'rinmasin.
    """

    __tablename__ = "sale_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    sale_id: Mapped[int] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), index=True, nullable=False
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )

    # Sotuv paytidagi holat — nusxa.
    product_name: Mapped[str] = mapped_column(String(300), nullable=False)
    barcode: Mapped[Optional[str]] = mapped_column(String(64))
    unit: Mapped[str] = mapped_column(String(16), default="dona", nullable=False)

    qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    # Katalogdagi narx — kassir uni o'zgartirgan bo'lsa, farqi ko'rinib
    # tursin (chekda "narx o'zgartirilgan" belgisi shundan chiqadi).
    catalog_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    discount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    # Foyda hisobi uchun — shu paytdagi tannarx.
    cost_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    # Shu satrdan qancha tovar qaytarilgan. Bir chekni bir necha marta
    # qisman qaytarish mumkin, shuning uchun bayroq emas, son.
    returned_qty: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), default=Decimal("0"), nullable=False
    )

    sale: Mapped["Sale"] = relationship("Sale", back_populates="items")
    product: Mapped[Optional["Product"]] = relationship("Product")

    @property
    def returnable_qty(self) -> Decimal:
        return self.qty - self.returned_qty


class DebtPayment(Base, TimestampMixin):
    """
    Nasiyaga to'lov.

    Chekka bog'lanadi: mijoz "hammasiga" emas, aniq chekka to'laydi.
    Bir necha chek bo'yicha to'lov — bir nechta yozuv.
    """

    __tablename__ = "debt_payments"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sale_id: Mapped[int] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), index=True
    )
    received_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_type: Mapped[str] = mapped_column(
        String(16), default=PAYMENT_CASH, nullable=False
    )
    note: Mapped[Optional[str]] = mapped_column(Text)

    sale: Mapped["Sale"] = relationship("Sale", back_populates="payments")


class HeldCart(Base, TimestampMixin):
    """
    Kutib turgan savat.

    Xaridor "hamyonimni unutibman" deb chiqib ketganda savat yopilmaydi,
    balki chetga qo'yiladi va kassir keyingi mijozga o'tadi. Bazada
    saqlanadi, brauzerda emas: kassir smenani boshqa qurilmada davom
    ettirishi mumkin, va localStorage tozalanib ketsa savat yo'qolmasligi
    kerak.

    Tarkibi JSONB — bu tugallanmagan hujjat, uning satrlari bo'yicha
    hisobot qurilmaydi, shuning uchun alohida jadval ortiqcha.
    """

    __tablename__ = "held_carts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    customer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL")
    )

    # Kassir qo'ygan nom ("Ko'k kurtkali yigit") yoki avtomatik yorliq.
    label: Mapped[Optional[str]] = mapped_column(String(120))
    # [{"product_id": 1, "name": "...", "qty": "2", "price": "12000", ...}]
    items: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

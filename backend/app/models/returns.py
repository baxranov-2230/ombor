"""
Qaytarishlar — ikki yo'nalishda.

`SaleReturn` — xaridor tovarni do'konga qaytardi: qoldiq oshadi, kassadan
pul chiqadi. `SupplierReturn` — do'kon tovarni yetkazib beruvchiga
qaytardi: qoldiq kamayadi, yetkazib beruvchiga qarz kamayadi.

Yo'nalishlar teskari bo'lgani uchun bitta jadvalda birlashtirilmagan:
belgisi bilan farqlanadigan summalar hisobotda doimiy chalkashlik
manbai bo'lardi.
"""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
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
    from app.models.partner import Customer, Supplier
    from app.models.sale import Sale
    from app.models.user import User


class SaleReturn(Base, TimestampMixin):
    """
    Xaridordan qaytarish.

    Odatda chekka bog'lanadi — shunda qaysi narxda sotilgani ma'lum
    bo'ladi va bir xil tovarni ikki marta qaytarib olishning oldi
    olinadi (`SaleItem.returned_qty`). Cheksiz ham mumkin: xaridor chekni
    yo'qotgan bo'lsa, joriy narxda qabul qilinadi.
    """

    __tablename__ = "sale_returns"
    __table_args__ = (Index("ix_salereturn_store_created", "store_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sale_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sales.id", ondelete="SET NULL"), index=True
    )
    customer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL")
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    doc_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    # Pul qanday qaytarildi: naqd, kartaga yoki qarzdan yechildi.
    refund_type: Mapped[str] = mapped_column(String(16), default="cash", nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(300))
    note: Mapped[Optional[str]] = mapped_column(Text)

    # Qaytarilgan tovar sotuvga yaroqli bo'lsa qoldiqqa qaytadi. Buzilgan
    # bo'lsa — yo'q, va uni alohida hisobdan chiqarish kerak bo'ladi.
    restock: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    is_canceled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    canceled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    items: Mapped[List["SaleReturnItem"]] = relationship(
        "SaleReturnItem",
        back_populates="sale_return",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    sale: Mapped[Optional["Sale"]] = relationship("Sale")
    customer: Mapped[Optional["Customer"]] = relationship("Customer", lazy="selectin")
    created_by: Mapped[Optional["User"]] = relationship("User", lazy="selectin")


class SaleReturnItem(Base):
    __tablename__ = "sale_return_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    sale_return_id: Mapped[int] = mapped_column(
        ForeignKey("sale_returns.id", ondelete="CASCADE"), index=True, nullable=False
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )
    # Chek satriga ishora — qaysi satrdan qaytarilgani.
    sale_item_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sale_items.id", ondelete="SET NULL")
    )

    product_name: Mapped[str] = mapped_column(String(300), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    sale_return: Mapped["SaleReturn"] = relationship(
        "SaleReturn", back_populates="items"
    )
    product: Mapped[Optional["Product"]] = relationship("Product")


class SupplierReturn(Base, TimestampMixin):
    """Yetkazib beruvchiga qaytarish."""

    __tablename__ = "supplier_returns"
    __table_args__ = (
        Index("ix_supplierreturn_store_created", "store_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    supplier_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), index=True
    )
    # Qaysi kirim bo'yicha qaytarilyapti.
    stock_in_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("stock_ins.id", ondelete="SET NULL")
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    doc_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    # Qaytarilgan summa qarzdan yechiladimi yoki pul qaytarib olinadimi.
    # "debt" — qarz kamayadi, "cash" — yetkazib beruvchi pulni qaytardi.
    settle_type: Mapped[str] = mapped_column(String(16), default="debt", nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(300))
    note: Mapped[Optional[str]] = mapped_column(Text)

    is_canceled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    canceled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    items: Mapped[List["SupplierReturnItem"]] = relationship(
        "SupplierReturnItem",
        back_populates="supplier_return",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    supplier: Mapped[Optional["Supplier"]] = relationship("Supplier", lazy="selectin")
    created_by: Mapped[Optional["User"]] = relationship("User", lazy="selectin")


class SupplierReturnItem(Base):
    __tablename__ = "supplier_return_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    supplier_return_id: Mapped[int] = mapped_column(
        ForeignKey("supplier_returns.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )
    stock_in_item_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("stock_in_items.id", ondelete="SET NULL")
    )

    product_name: Mapped[str] = mapped_column(String(300), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    # Qaytarish narxi — kelgan narx bo'yicha, sotuv narxi bo'yicha emas.
    cost_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    supplier_return: Mapped["SupplierReturn"] = relationship(
        "SupplierReturn", back_populates="items"
    )
    product: Mapped[Optional["Product"]] = relationship("Product")


class SupplierPayment(Base, TimestampMixin):
    """
    Yetkazib beruvchiga to'lov.

    Kirim hujjatiga bog'lanishi shart emas: do'kon "umuman qarzdan" ham
    to'lashi mumkin. Hujjat ko'rsatilsa, aynan o'sha partiyaning qarzi
    kamayadi; ko'rsatilmasa — eng eski qarzlardan boshlab yopiladi.
    """

    __tablename__ = "supplier_payments"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stock_in_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("stock_ins.id", ondelete="SET NULL"), index=True
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_type: Mapped[str] = mapped_column(
        String(16), default="cash", nullable=False
    )
    note: Mapped[Optional[str]] = mapped_column(Text)

    is_canceled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    supplier: Mapped["Supplier"] = relationship("Supplier")

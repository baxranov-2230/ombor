"""Onlayn do'kon: buyurtmalar, bannerlar."""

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
    from app.models.partner import Customer
    from app.models.user import User


# Buyurtma holatlari. Ketma-ketlik: new → accepted → ready → delivered.
# Har qanday bosqichda `canceled` bo'lishi mumkin.
ORDER_STATUSES = ("new", "accepted", "ready", "delivered", "canceled")


class Order(Base, TimestampMixin):
    """
    Onlayn buyurtma.

    Chekdan farqi: buyurtma hali savdo emas. Tovar zaxiraga olinmaydi va
    qoldiq kamaymaydi — faqat "yetkazildi" holatiga o'tganda `Sale`
    yaratiladi va aynan o'sha qoldiqni kamaytiradi. Aks holda bekor
    qilingan har bir buyurtma qoldiqni qaytarish amalini talab qilardi.
    """

    __tablename__ = "orders"
    __table_args__ = (Index("ix_order_store_created", "store_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), index=True
    )

    order_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Xaridor ma'lumotlari — mijoz kartochkasi bo'lmasligi ham mumkin
    # (birinchi marta buyurtma bergan odam).
    customer_name: Mapped[Optional[str]] = mapped_column(String(200))
    customer_phone: Mapped[Optional[str]] = mapped_column(String(32))
    delivery_address: Mapped[Optional[str]] = mapped_column(String(400))
    delivery_lat: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 7))
    delivery_lon: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 7))
    comment: Mapped[Optional[str]] = mapped_column(Text)

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    delivery_fee: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    status: Mapped[str] = mapped_column(String(16), default="new", nullable=False)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    canceled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    cancel_reason: Mapped[Optional[str]] = mapped_column(String(300))

    handled_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    # Yakunlanganda yaratilgan chek.
    #
    # `use_alter=True` — bu yerda halqa bor: buyurtma chekka, chek esa
    # buyurtmaga ishora qiladi (`Sale.order_id`). Ikkalasi ham kerak:
    # buyurtmadan chekka o'tish ham, chekdan buyurtmaga qaytish ham
    # bir xil darajada tez-tez talab qilinadi. Halqa bilan jadvallarni
    # yaratish tartibini aniqlab bo'lmaydi, shuning uchun bu cheklov
    # alohida ALTER TABLE bilan, ikkala jadval tayyor bo'lgach qo'shiladi.
    sale_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sales.id", ondelete="SET NULL", use_alter=True, name="fk_order_sale")
    )

    items: Mapped[List["OrderItem"]] = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    customer: Mapped[Optional["Customer"]] = relationship("Customer", lazy="joined")


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )

    product_name: Mapped[str] = mapped_column(String(300), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="items")
    product: Mapped[Optional["Product"]] = relationship("Product")


class Banner(Base, TimestampMixin):
    """Onlayn do'kon bosh sahifasidagi banner."""

    __tablename__ = "banners"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )

    title: Mapped[Optional[str]] = mapped_column(String(200))
    image_path: Mapped[str] = mapped_column(String(300), nullable=False)
    # Bosilganda ochiladigan havola yoki tovar.
    link_url: Mapped[Optional[str]] = mapped_column(String(500))
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL")
    )

    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Notification(Base, TimestampMixin):
    """
    Bildirishnoma: yangi buyurtma, tovar tugadi, qarz muddati yetdi.

    Do'konga bog'lanadi, foydalanuvchiga emas: "tovar tugadi" xabari
    kim ishlab turgan bo'lsa o'shanga ko'rinishi kerak. `read_by` —
    kim o'qiganlarning ro'yxati emas, balki bitta bayroq: kassada
    bildirishnoma jamoaviy, "men o'qidim" degani "hammamiz ko'rdik".
    """

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notif_store_created", "store_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # "order" | "low_stock" | "debt_due" | "system"
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[Optional[str]] = mapped_column(Text)
    # Bosilganda qaysi ekranga o'tish: "orders/12", "products/45".
    link: Mapped[Optional[str]] = mapped_column(String(200))

    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

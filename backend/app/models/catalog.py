"""Katalog: kategoriyalar va tovarlar."""

from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.search_text import build_search_text
from app.db.base_class import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.store import Store


class Category(Base, TimestampMixin):
    """Tovar kategoriyasi. Bir darajali — kassada chiplar ko'rinishida."""

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("store_id", "name", name="uq_category_store_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Kassada chip rangi — sotuvchi tovarni rangi bo'yicha tezroq topadi.
    color: Mapped[Optional[str]] = mapped_column(String(16))
    icon: Mapped[Optional[str]] = mapped_column(String(64))
    # Ro'yxatdagi tartib. Eng ko'p sotiladigan kategoriya birinchi
    # turishi kerak, alifbo tartibi bu yerda foydasiz.
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    store: Mapped["Store"] = relationship("Store")
    products: Mapped[List["Product"]] = relationship(
        "Product", back_populates="category"
    )


class Product(Base, TimestampMixin):
    """
    Tovar.

    Qoldiq (`stock`) aynan shu yerda saqlanadi va har bir hujjat
    (sotuv, kirim, qaytarish, hisobdan chiqarish, audit) uni o'zgartiradi.
    Muqobil yo'l — qoldiqni har safar harakatlar yig'indisidan hisoblash —
    to'g'riroq, lekin kassada tovar ro'yxati soniyada bir necha marta
    chiziladi va bunday hisoblash uni sekinlashtirardi. Nomuvofiqlik
    xavfi audit (inventarizatsiya) bilan yopiladi.
    """

    __tablename__ = "products"
    __table_args__ = (
        # Shtrix-kod do'kon ichida takrorlanmaydi. Global unique emas:
        # bir xil Coca-Cola'ni yuzta do'kon sotadi.
        UniqueConstraint("store_id", "barcode", name="uq_product_store_barcode"),
        # Kassadagi qidiruv — nom bo'yicha, do'kon ichida.
        Index("ix_product_store_name", "store_id", "name"),
        # Noaniq (trigram) qidiruv: «ro'chka» → «Ruchka», ILIKE '%...%' ham
        # shu indeks bilan ishlaydi.
        Index(
            "ix_product_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), index=True
    )

    name: Mapped[str] = mapped_column(String(300), nullable=False)
    # NULL bo'lishi mumkin: bozordan olingan tovarda kod bo'lmasligi
    # mumkin. Kerak bo'lsa "Shtrix-kod chop etish" bo'limida ichki kod
    # beriladi.
    barcode: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    # Ichki artikul.
    sku: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    description: Mapped[Optional[str]] = mapped_column(Text)
    # Batafsil tasnif: xalqona nomlar, sinonimlar, ruscha nomi — «qizil
    # chiqilloq ruchka, avtomat ruchka, гелевая ручка». `description` dan
    # alohida: u onlayn do'konda xaridorga ko'rinadi, bu esa faqat
    # qidiruv uchun va xaridorga ko'rsatilmaydi.
    search_keywords: Mapped[Optional[str]] = mapped_column(Text)
    # Nom + tasnif, normallashtirilgan (kirill → lotin, tutuq belgisiz,
    # q→k ...). Qo'lda yozilmaydi — pastdagi hodisa har saqlashda
    # qayta hisoblaydi. Batafsil: `app/core/search_text.py`.
    search_text: Mapped[str] = mapped_column(
        Text, default="", server_default="", nullable=False
    )
    image_path: Mapped[Optional[str]] = mapped_column(String(300))

    # --- Narxlar ---
    # Tannarx: oxirgi kirim narxi. Foyda shu bo'yicha hisoblanadi.
    # `can_view_purchase_price` ruxsatisiz xodimga ko'rsatilmaydi.
    cost_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    sale_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    # Ulgurji narx va undan boshlanadigan miqdor. Nol bo'lsa ishlatilmaydi.
    wholesale_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    wholesale_min_qty: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), default=Decimal("0"), nullable=False
    )

    # --- Qoldiq ---
    stock: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), default=Decimal("0"), nullable=False
    )
    # O'lchov birligi: "dona", "kg", "litr", "metr". Kassa shu bo'yicha
    # kasrli miqdorga ruxsat beradimi-yo'qmi degan qarorni qabul qiladi.
    unit: Mapped[str] = mapped_column(String(16), default="dona", nullable=False)
    # Kasrli miqdor mumkinmi (kg — ha, dona — yo'q). `unit` dan avtomatik
    # chiqarilmaydi: do'kon "dona" ni ham yarimta sotishi mumkin.
    allow_fractional: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Shu tovar uchun alohida "kam qoldi" chegarasi. NULL — do'kon
    # sozlamasidagi umumiy qiymat ishlatiladi.
    low_stock_threshold: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 3))

    # --- Kassa ko'rinishi ---
    # Sevimli tovarlar kassa gridida birinchi bo'lib chiqadi: non, paket,
    # sigaret — kunda yuz marta bosiladigan tugmalar qidirilmasligi kerak.
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # --- Onlayn do'kon ---
    shop_visible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Chegirma foizi — "Chegirmali tovarlar" bo'limi shu bo'yicha tuziladi.
    shop_discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0"), nullable=False
    )

    store: Mapped["Store"] = relationship("Store")
    category: Mapped[Optional["Category"]] = relationship(
        "Category", back_populates="products"
    )

    @property
    def profit_per_unit(self) -> Decimal:
        return self.sale_price - self.cost_price

    def price_for_qty(self, qty: Decimal) -> Decimal:
        """
        Miqdorga mos narx.

        Ulgurji narx faqat ikkala shart bajarilganda ishlaydi: narxning
        o'zi qo'yilgan va miqdor chegaradan kam emas. Aks holda oddiy
        sotuv narxi — nol qo'yilgan ulgurji narx tovarni bepul qilib
        yubormasligi kerak.
        """
        if self.wholesale_price > 0 and self.wholesale_min_qty > 0:
            if qty >= self.wholesale_min_qty:
                return self.wholesale_price
        return self.sale_price


@event.listens_for(Product, "before_insert")
@event.listens_for(Product, "before_update")
def _fill_search_text(mapper, connection, target: Product) -> None:
    """
    `search_text` ni nom va tasnifdan qayta hisoblaydi.

    Endpoint emas, model darajasida: tovar formadan ham, Excel
    importdan ham, seed skriptidan ham yaratiladi — birortasida
    unutib qoldirilsa, tovar qidiruvda ko'rinmay qolardi.
    """
    target.search_text = build_search_text(target.name, target.search_keywords)

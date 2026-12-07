"""Do'kon — tizimning ijara birligi (tenant)."""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User


class Store(Base, TimestampMixin):
    """
    Do'kon.

    Tizimdagi HAMMA ma'lumot shu yozuvga bog'langan: tovar ham, chek ham,
    xodim ham. Ajratish bitta ustun — `store_id` — orqali amalga oshadi,
    alohida baza yoki sxema ochilmaydi: do'konlar soni ko'p, ma'lumoti esa
    kichik, shuning uchun bitta jadvalda saqlash ancha arzon tushadi.
    """

    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    # --- Tur va ierarxiya ---
    # Do'kon turi ("household", "grocery", "clothing" ...). Boshlang'ich
    # kategoriyalar va tovar formasidagi o'lchov birliklari shundan
    # kelib chiqadi. Ro'yxat: `app/core/store_types.py`.
    store_type: Mapped[str] = mapped_column(
        String(32), default="general", server_default="general", nullable=False
    )
    # Quyi do'kon bo'lsa — uni yaratgan asosiy do'kon. NULL — mustaqil
    # (asosiy) do'kon. Asosiy do'kon o'chsa quyi do'konlar qoladi.
    parent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("stores.id", ondelete="SET NULL"), index=True
    )

    # --- Aloqa ---
    phone: Mapped[Optional[str]] = mapped_column(String(32))
    address: Mapped[Optional[str]] = mapped_column(String(300))

    # --- Chek uchun ---
    # Chek tepasida chiqadigan matn va pastdagi minnatdorchilik. Bo'sh
    # bo'lsa do'kon nomi va standart matn ishlatiladi.
    receipt_header: Mapped[Optional[str]] = mapped_column(Text)
    receipt_footer: Mapped[Optional[str]] = mapped_column(Text)
    logo_path: Mapped[Optional[str]] = mapped_column(String(300))

    # --- Mahalliylashtirish ---
    # Valyuta kodi (UZS, RUB, KZT, USD...). Kurs saqlanmaydi — do'kon
    # bitta valyutada ishlaydi, konvertatsiya kassaning vazifasi emas.
    currency: Mapped[str] = mapped_column(String(8), default="UZS", nullable=False)
    # Interfeys tili: "uz" yoki "ru". Yangi xodim shu tilni meros oladi.
    language: Mapped[str] = mapped_column(String(8), default="uz", nullable=False)
    timezone: Mapped[str] = mapped_column(
        String(64), default="Asia/Tashkent", nullable=False
    )

    # --- Savdo qoidalari ---
    # Qoldiq nolga tushganda ham sotishga ruxsat berilsinmi. Ba'zi
    # do'konlarda tovar hisobi taxminiy yuritiladi va "qoldiq yo'q" degan
    # to'siq faqat xalaqit beradi; boshqasida bu ataylab qattiq bo'lishi
    # kerak. Xodim darajasida `can_sell_negative` bilan yana bir bor
    # cheklanadi.
    allow_negative_stock: Mapped[bool] = mapped_column(Boolean, default=False)
    # Kam qolgan tovar chegarasi: qoldiq shu sondan past bo'lsa, kassada
    # sariq belgi chiqadi. Tovar darajasida alohida qiymat qo'yish mumkin.
    low_stock_threshold: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), default=Decimal("5"), nullable=False
    )
    # Chek raqami. Har sotuvda oshadi. Do'kon ichida uzluksiz bo'lishi
    # kerak, shuning uchun global ketma-ketlik emas, aynan shu ustun.
    receipt_counter: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # --- Onlayn do'kon ---
    shop_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    shop_slug: Mapped[Optional[str]] = mapped_column(String(64), unique=True, index=True)
    shop_about: Mapped[Optional[str]] = mapped_column(Text)
    shop_lat: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 7))
    shop_lon: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 7))
    shop_delivery_fee: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )
    shop_min_order: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), nullable=False
    )

    # --- Obuna ---
    # "free" | "trial" | "premium". Chegaralar `config.py` da.
    plan: Mapped[str] = mapped_column(String(16), default="trial", nullable=False)
    plan_expires_at: Mapped[Optional[date]] = mapped_column(Date)
    # Hamkor kodi — bu do'konni kim taklif qilgan.
    referred_by: Mapped[Optional[str]] = mapped_column(String(32))
    # Shu do'konning o'z hamkor kodi (boshqalarni taklif qilish uchun).
    referral_code: Mapped[Optional[str]] = mapped_column(String(32), unique=True, index=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    users: Mapped[List["User"]] = relationship(
        "User", back_populates="store", cascade="all, delete-orphan"
    )

    @property
    def is_premium(self) -> bool:
        """
        Pullik imkoniyatlar ochiqmi.

        Sinov muddati ham premium hisoblanadi — yangi do'kon hamma
        narsani ko'rib chiqa olishi kerak, aks holda nimaga pul
        to'layotganini bilmaydi. Muddat o'tgan bo'lsa `plan` maydoni
        hali "premium" tursa ham, javob `False`.
        """
        if self.plan not in ("premium", "trial"):
            return False
        if self.plan_expires_at is None:
            return self.plan == "premium"
        return self.plan_expires_at >= date.today()


class Subscription(Base, TimestampMixin):
    """
    To'lov tarixi.

    `Store.plan` — hozirgi holat, bu jadval esa "qachon, qancha, qaysi
    reja uchun to'landi" degan yozuv. Ikkalasi kerak: holatni har safar
    tarixdan hisoblab chiqarish qimmat, tarixsiz esa hisob-kitob
    yuritib bo'lmaydi.
    """

    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )

    plan: Mapped[str] = mapped_column(String(16), nullable=False)
    # Necha oyga.
    months: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="UZS", nullable=False)

    starts_at: Mapped[date] = mapped_column(Date, nullable=False)
    ends_at: Mapped[date] = mapped_column(Date, nullable=False)

    # "pending" | "paid" | "canceled"
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    # To'lov tizimidan kelgan identifikator (Payme, Click, ...).
    payment_ref: Mapped[Optional[str]] = mapped_column(String(128))
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    store: Mapped["Store"] = relationship("Store")

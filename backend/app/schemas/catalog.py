"""Kategoriya va tovar sxemalari."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, model_validator


# --- Kategoriya ---------------------------------------------------------------
class CategoryBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    color: Optional[str] = Field(default=None, max_length=16)
    icon: Optional[str] = Field(default=None, max_length=64)
    sort_order: int = 0
    is_active: bool = True


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    color: Optional[str] = Field(default=None, max_length=16)
    icon: Optional[str] = Field(default=None, max_length=64)
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class CategoryOut(CategoryBase):
    id: int
    # Ro'yxatda "12 ta tovar" yozuvi uchun — har bir kategoriya uchun
    # alohida so'rov yubormaslik kerak.
    product_count: int = 0

    model_config = {"from_attributes": True}


# --- Tovar --------------------------------------------------------------------
class ProductBase(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    category_id: Optional[int] = None
    barcode: Optional[str] = Field(default=None, max_length=64)
    sku: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = None
    # Sinonimlar va xalqona nomlar — kassadagi (ovozli ham) qidiruv uchun.
    search_keywords: Optional[str] = Field(default=None, max_length=1000)

    cost_price: Decimal = Field(default=Decimal("0"), ge=0)
    sale_price: Decimal = Field(default=Decimal("0"), ge=0)
    wholesale_price: Decimal = Field(default=Decimal("0"), ge=0)
    wholesale_min_qty: Decimal = Field(default=Decimal("0"), ge=0)

    unit: str = Field(default="dona", max_length=16)
    allow_fractional: bool = False
    low_stock_threshold: Optional[Decimal] = Field(default=None, ge=0)

    is_favorite: bool = False
    is_active: bool = True
    shop_visible: bool = False
    shop_discount_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)

    @model_validator(mode="after")
    def _check_wholesale(self):
        """
        Ulgurji narx faqat miqdor chegarasi bilan birga ma'noga ega.

        Chegarasiz ulgurji narx "bittasiga ham ulgurji narx" degani
        bo'lib qolardi — bu deyarli har doim kiritishdagi xato.
        """
        if self.wholesale_price > 0 and self.wholesale_min_qty <= 0:
            raise ValueError(
                "Ulgurji narx qo'yilgan bo'lsa, eng kam miqdor ham ko'rsatilishi kerak"
            )
        return self

    @model_validator(mode="after")
    def _normalize_barcode(self):
        # Bo'sh satr NULL'ga aylanadi: aks holda ikkinchi bo'sh
        # shtrix-kodli tovar unique cheklovga urilardi.
        if self.barcode is not None and not self.barcode.strip():
            self.barcode = None
        if self.sku is not None and not self.sku.strip():
            self.sku = None
        return self


class ProductCreate(ProductBase):
    # Boshlang'ich qoldiq. Keyinchalik faqat hujjatlar orqali o'zgaradi.
    stock: Decimal = Field(default=Decimal("0"))


class ProductUpdate(BaseModel):
    """
    Tovarni tahrirlash.

    `stock` ATAYLAB yo'q: qoldiq faqat hujjat orqali o'zgaradi (kirim,
    hisobdan chiqarish, audit). Aks holda "kim va nima uchun o'zgartirdi"
    degan savol javobsiz qolardi va hisobot tiklab bo'lmas holga kelardi.
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=300)
    category_id: Optional[int] = None
    barcode: Optional[str] = Field(default=None, max_length=64)
    sku: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = None
    # Sinonimlar va xalqona nomlar — kassadagi (ovozli ham) qidiruv uchun.
    search_keywords: Optional[str] = Field(default=None, max_length=1000)

    cost_price: Optional[Decimal] = Field(default=None, ge=0)
    sale_price: Optional[Decimal] = Field(default=None, ge=0)
    wholesale_price: Optional[Decimal] = Field(default=None, ge=0)
    wholesale_min_qty: Optional[Decimal] = Field(default=None, ge=0)

    unit: Optional[str] = Field(default=None, max_length=16)
    allow_fractional: Optional[bool] = None
    low_stock_threshold: Optional[Decimal] = Field(default=None, ge=0)

    is_favorite: Optional[bool] = None
    is_active: Optional[bool] = None
    shop_visible: Optional[bool] = None
    shop_discount_percent: Optional[Decimal] = Field(default=None, ge=0, le=100)


class ProductOut(BaseModel):
    id: int
    name: str
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    barcode: Optional[str] = None
    sku: Optional[str] = None
    description: Optional[str] = None
    search_keywords: Optional[str] = None
    image_path: Optional[str] = None

    # Tannarx `can_view_purchase_price` ruxsatisiz xodimga NULL bo'lib
    # keladi — maydonni butunlay olib tashlash frontendni ikki xil
    # javob shakliga tayyorlashni talab qilardi.
    cost_price: Optional[Decimal] = None
    sale_price: Decimal
    wholesale_price: Decimal
    wholesale_min_qty: Decimal

    stock: Decimal
    unit: str
    allow_fractional: bool
    low_stock_threshold: Optional[Decimal] = None
    is_low_stock: bool = False

    is_favorite: bool
    is_active: bool
    shop_visible: bool
    shop_discount_percent: Decimal

    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProductBrief(BaseModel):
    """Kassa gridi uchun qisqartirilgan ko'rinish."""

    id: int
    name: str
    category_id: Optional[int] = None
    barcode: Optional[str] = None
    sale_price: Decimal
    stock: Decimal
    unit: str
    allow_fractional: bool
    is_favorite: bool
    image_path: Optional[str] = None
    # Kassadagi mahalliy qidiruv tasnif bo'yicha ham izlaydi.
    search_keywords: Optional[str] = None

    model_config = {"from_attributes": True}


class SmartSearchIn(BaseModel):
    """
    Aqlli (ovozli) qidiruv so'rovi.

    Bitta matn emas, ro'yxat: brauzer nutqni tanishda bir nechta variant
    qaytaradi («qizil ruchka», «qizil ro'chka», ...). Server har birini
    sinab ko'radi va eng yaxshi moslikni tanlaydi — birinchi variant
    har doim ham to'g'risi bo'lavermaydi.
    """

    transcripts: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(
        min_length=1, max_length=5
    )
    limit: int = Field(default=8, ge=1, le=20)


class SmartSearchHit(ProductBrief):
    # 0..1 — trigram va so'z darajasidagi moslik o'rtachasi. Frontend uni
    # ko'rsatmaydi, lekin sozlashda (chegaralarni tanlashda) foydali.
    score: float


class SmartSearchOut(BaseModel):
    # Qaysi variant tanlandi va undan nima qidirildi.
    transcript: str
    query: str
    # Aytilgan miqdor («uchta» → 3). Aytilmagan bo'lsa — NULL, kassa 1 oladi.
    quantity: Optional[Decimal] = None
    # single — bitta aniq moslik, savatga darhol qo'shiladi;
    # multiple — bir nechta o'xshash tovar, kassir tanlaydi;
    # none — hech narsa topilmadi.
    match: Literal["single", "multiple", "none"]
    items: list[SmartSearchHit]


class VoiceBatchIn(BaseModel):
    """
    Ro'yxatni ovoz bilan aytish: «ikkita ruchka, uchta daftar va o'chirg'ich».

    `transcripts` — butun iboraning variantlari (bittalik qidiruvdagidek).
    """

    transcripts: list[Annotated[str, Field(min_length=1, max_length=600)]] = Field(
        min_length=1, max_length=3
    )
    # Har bir tovar uchun nechta variant qaytarilsin (aniqlashtirish uchun).
    limit: int = Field(default=6, ge=1, le=10)


class VoiceBatchItem(BaseModel):
    # Kassir aytgan ibora — asl so'zlarda («uchta katak daftar»).
    text: str
    query: str
    quantity: Optional[Decimal] = None
    # exact_match — savatga qo'shishga tayyor (items[0]);
    # multiple_matches — kassir tanlaydi (items);
    # not_found — topilmadi; items — taxminiy takliflar (bo'sh bo'lishi mumkin).
    status: Literal["exact_match", "multiple_matches", "not_found"]
    items: list[SmartSearchHit]


class VoiceBatchOut(BaseModel):
    transcript: str
    results: list[VoiceBatchItem]


class StockAdjust(BaseModel):
    """
    Qoldiqni to'g'ridan-to'g'ri tuzatish (faqat ega uchun).

    Odatiy yo'l — kirim yoki audit hujjati. Bu esa zaxira variant:
    boshlang'ich qoldiqni kiritishda yoki ochiq xatoni tuzatishda.
    Sabab MAJBURIY — keyin "bu nima edi?" degan savol chiqmasligi kerak.
    """

    stock: Decimal
    reason: str = Field(min_length=3, max_length=300)

"""
Do'kon turlari: har bir turga mos kategoriyalar va o'lchov birliklari.

Asosiy admin quyi do'kon yaratayotganda turini tanlaydi ("Oziq-ovqat",
"Kiyim-kechak", "Xo'jalik mollari" ...). Tanlangan turga qarab:

  * do'konga boshlang'ich kategoriyalar yoziladi (keyin ega ularni
    o'zgartira oladi — bu faqat boshlang'ich to'plam);
  * tovar formasida faqat shu turga mos o'lchov birliklari chiqadi.

Nega ro'yxat kodda, bazada emas — `permissions.py` dagi sabab bilan bir
xil: turlar dastur imkoniyati bilan birga o'zgaradi, jadval esa har
safar migratsiya + seed talab qilardi.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Unit:
    # Bazaga aynan shu yoziladi (`Product.unit`) va chekda ko'rinadi.
    code: str
    label_uz: str
    label_ru: str
    # Kasrli miqdor odatiymi (kg — ha, dona — yo'q). Tovar formasida
    # birlik tanlanganda "kasrli miqdor" katakchasi shu bo'yicha yoqiladi.
    fractional: bool = False


@dataclass(frozen=True)
class StoreType:
    code: str
    label_uz: str
    label_ru: str
    # MUI ikonka nomi (frontend shu bo'yicha tanlaydi).
    icon: str
    color: str
    # (nom, rang) — boshlang'ich kategoriyalar, ro'yxatdagi tartibda.
    categories: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    # `UNITS` dagi kodlar. Birinchisi — yangi tovar uchun standart birlik.
    units: tuple[str, ...] = field(default_factory=tuple)


# --- O'lchov birliklari ------------------------------------------------------
UNITS: dict[str, Unit] = {
    u.code: u
    for u in (
        Unit("dona", "dona", "шт"),
        Unit("juft", "juft", "пара"),
        Unit("komplekt", "komplekt", "компл."),
        Unit("pachka", "pachka", "пачка"),
        Unit("quti", "quti", "коробка"),
        Unit("paket", "paket", "пакет"),
        Unit("blok", "blok", "блок"),
        Unit("rulon", "rulon", "рулон"),
        Unit("qop", "qop", "мешок"),
        Unit("list", "list", "лист"),
        Unit("flakon", "flakon", "флакон"),
        Unit("tuba", "tuba", "туба"),
        Unit("blister", "blister", "блистер"),
        Unit("ampula", "ampula", "ампула"),
        Unit("kg", "kg", "кг", fractional=True),
        Unit("gramm", "gramm", "г", fractional=True),
        Unit("tonna", "tonna", "т", fractional=True),
        Unit("litr", "litr", "л", fractional=True),
        Unit("ml", "ml", "мл", fractional=True),
        Unit("metr", "metr", "м", fractional=True),
        Unit("m²", "m²", "м²", fractional=True),
        Unit("m³", "m³", "м³", fractional=True),
    )
}


# --- Do'kon turlari ----------------------------------------------------------
STORE_TYPES: dict[str, StoreType] = {
    t.code: t
    for t in (
        StoreType(
            code="household",
            label_uz="Xo'jalik mollari (xozmak)",
            label_ru="Хозяйственные товары",
            icon="CleaningServices",
            color="#A78BFA",
            categories=(
                ("Idish-tovoq", "#22D3EE"),
                ("Oshxona anjomlari", "#F59E0B"),
                ("Tozalash vositalari", "#4ADE80"),
                ("Kir yuvish vositalari", "#818CF8"),
                ("Shaxsiy gigiyena", "#F472B6"),
                ("Plastik buyumlar", "#38BDF8"),
                ("Elektr mollari", "#FACC15"),
                ("Santexnika", "#2DD4BF"),
                ("Asbob-uskunalar", "#FB923C"),
                ("Bog' va hovli", "#84CC16"),
                ("Qadoqlash va paketlar", "#A3A3A3"),
                ("Uy-ro'zg'or buyumlari", "#C084FC"),
            ),
            units=(
                "dona", "juft", "komplekt", "pachka", "quti", "paket",
                "rulon", "metr", "kg", "litr",
            ),
        ),
        StoreType(
            code="grocery",
            label_uz="Oziq-ovqat",
            label_ru="Продукты питания",
            icon="LocalGroceryStore",
            color="#4ADE80",
            categories=(
                ("Ichimliklar", "#22D3EE"),
                ("Non va shirinliklar", "#F59E0B"),
                ("Sut mahsulotlari", "#818CF8"),
                ("Go'sht va kolbasa", "#F87171"),
                ("Bakaleya", "#4ADE80"),
                ("Meva va sabzavot", "#84CC16"),
                ("Konserva", "#FB923C"),
                ("Qandolat", "#F472B6"),
                ("Muzlatilgan mahsulotlar", "#38BDF8"),
                ("Choy va kofe", "#A16207"),
            ),
            units=("dona", "kg", "gramm", "litr", "pachka", "quti", "blok", "paket"),
        ),
        StoreType(
            code="clothing",
            label_uz="Kiyim-kechak",
            label_ru="Одежда и обувь",
            icon="Checkroom",
            color="#F472B6",
            categories=(
                ("Erkaklar kiyimi", "#38BDF8"),
                ("Ayollar kiyimi", "#F472B6"),
                ("Bolalar kiyimi", "#FACC15"),
                ("Ustki kiyim", "#818CF8"),
                ("Sport kiyimi", "#4ADE80"),
                ("Ichki kiyim", "#C084FC"),
                ("Poyabzal", "#FB923C"),
                ("Bosh kiyim", "#2DD4BF"),
                ("Aksessuarlar", "#A3A3A3"),
            ),
            units=("dona", "juft", "komplekt", "metr"),
        ),
        StoreType(
            code="building",
            label_uz="Qurilish mollari",
            label_ru="Строительные материалы",
            icon="Construction",
            color="#FB923C",
            categories=(
                ("Sement va quruq aralashmalar", "#A3A3A3"),
                ("G'isht va blok", "#F87171"),
                ("Metall prokat", "#94A3B8"),
                ("Yog'och materiallar", "#A16207"),
                ("Bo'yoq va laklar", "#F472B6"),
                ("Plitka va pol qoplamalari", "#22D3EE"),
                ("Izolyatsiya", "#FACC15"),
                ("Mahkamlagichlar", "#818CF8"),
                ("Santexnika", "#2DD4BF"),
                ("Elektr jihozlari", "#F59E0B"),
                ("Asbob-uskunalar", "#FB923C"),
            ),
            units=(
                "dona", "kg", "tonna", "qop", "metr", "m²", "m³", "litr",
                "list", "rulon", "pachka", "komplekt",
            ),
        ),
        StoreType(
            code="pharmacy",
            label_uz="Dorixona",
            label_ru="Аптека",
            icon="LocalPharmacy",
            color="#2DD4BF",
            categories=(
                ("Dori vositalari", "#F87171"),
                ("Vitaminlar va BAD", "#FACC15"),
                ("Tibbiy buyumlar", "#38BDF8"),
                ("Gigiyena", "#4ADE80"),
                ("Ona va bola", "#F472B6"),
                ("Ortopediya", "#818CF8"),
                ("Dorixona kosmetikasi", "#C084FC"),
            ),
            units=("dona", "pachka", "blister", "flakon", "ampula", "tuba", "quti"),
        ),
        StoreType(
            code="cosmetics",
            label_uz="Kosmetika va parfyumeriya",
            label_ru="Косметика и парфюмерия",
            icon="Spa",
            color="#C084FC",
            categories=(
                ("Parfyumeriya", "#C084FC"),
                ("Dekorativ kosmetika", "#F472B6"),
                ("Yuz parvarishi", "#FACC15"),
                ("Tana parvarishi", "#4ADE80"),
                ("Soch parvarishi", "#38BDF8"),
                ("Erkaklar uchun", "#94A3B8"),
                ("Aksessuarlar", "#A3A3A3"),
            ),
            units=("dona", "komplekt", "flakon", "tuba", "quti", "ml"),
        ),
        StoreType(
            code="electronics",
            label_uz="Elektronika va maishiy texnika",
            label_ru="Электроника и бытовая техника",
            icon="Devices",
            color="#38BDF8",
            categories=(
                ("Telefonlar", "#38BDF8"),
                ("Telefon aksessuarlari", "#22D3EE"),
                ("Kompyuter texnikasi", "#818CF8"),
                ("Audio va video", "#F472B6"),
                ("Yirik maishiy texnika", "#94A3B8"),
                ("Kichik maishiy texnika", "#FACC15"),
                ("Kabel va adapterlar", "#A3A3A3"),
            ),
            units=("dona", "komplekt", "metr", "quti"),
        ),
        StoreType(
            code="stationery",
            label_uz="Kanselyariya va kitoblar",
            label_ru="Канцтовары и книги",
            icon="EditNote",
            color="#FACC15",
            categories=(
                ("Yozuv buyumlari", "#38BDF8"),
                ("Daftar va bloknotlar", "#4ADE80"),
                ("Qog'oz mahsulotlari", "#A3A3A3"),
                ("Maktab anjomlari", "#FACC15"),
                ("Ofis jihozlari", "#818CF8"),
                ("Ijodkorlik", "#F472B6"),
                ("Kitoblar", "#FB923C"),
            ),
            units=("dona", "pachka", "quti", "komplekt", "list"),
        ),
        StoreType(
            code="autoparts",
            label_uz="Avtoehtiyot qismlar",
            label_ru="Автозапчасти",
            icon="DirectionsCar",
            color="#94A3B8",
            categories=(
                ("Dvigatel qismlari", "#94A3B8"),
                ("Tormoz tizimi", "#F87171"),
                ("Filtrlar", "#4ADE80"),
                ("Moylar va suyuqliklar", "#FACC15"),
                ("Elektr jihozlari", "#F59E0B"),
                ("Shina va disklar", "#A3A3A3"),
                ("Kuzov qismlari", "#38BDF8"),
                ("Avto aksessuarlar", "#C084FC"),
            ),
            units=("dona", "juft", "komplekt", "litr", "metr"),
        ),
        StoreType(
            code="general",
            label_uz="Aralash (universal) do'kon",
            label_ru="Универсальный магазин",
            icon="Storefront",
            color="#22D3EE",
            categories=(
                ("Oziq-ovqat", "#4ADE80"),
                ("Ichimliklar", "#22D3EE"),
                ("Xo'jalik mollari", "#A78BFA"),
                ("Gigiyena", "#F472B6"),
                ("Kanselyariya", "#FACC15"),
                ("Boshqa", "#A3A3A3"),
            ),
            units=("dona", "kg", "litr", "metr", "pachka", "quti", "paket", "juft", "komplekt"),
        ),
    )
}

DEFAULT_STORE_TYPE = "general"
STORE_TYPE_CODES: frozenset[str] = frozenset(STORE_TYPES)


def get_store_type(code: str | None) -> StoreType:
    """Noma'lum yoki bo'sh kod — universal tur (eski do'konlar uchun)."""
    return STORE_TYPES.get(code or "", STORE_TYPES[DEFAULT_STORE_TYPE])


def units_for(code: str | None) -> list[Unit]:
    return [UNITS[u] for u in get_store_type(code).units]


def serialize_type(t: StoreType) -> dict:
    """API javobi uchun: tur + uning kategoriyalari va birliklari."""
    return {
        "code": t.code,
        "label_uz": t.label_uz,
        "label_ru": t.label_ru,
        "icon": t.icon,
        "color": t.color,
        "categories": [{"name": n, "color": c} for n, c in t.categories],
        "units": [serialize_unit(UNITS[u]) for u in t.units],
    }


def serialize_unit(u: Unit) -> dict:
    return {
        "code": u.code,
        "label_uz": u.label_uz,
        "label_ru": u.label_ru,
        "fractional": u.fractional,
    }

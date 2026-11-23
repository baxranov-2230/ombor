"""
Xodim ruxsatlari — yagona manba.

Do'kon egasida (owner) ruxsat tushunchasi umuman yo'q: u hamma narsani
qila oladi. Ruxsatlar faqat yollangan xodimlarga tegishli va `User.permissions`
JSON maydonida `{"can_sell": true, ...}` ko'rinishida saqlanadi.

Nega ro'yxat kodda, bazada emas: ruxsatlar to'plami dastur imkoniyatlari
bilan birga o'zgaradi (yangi ekran → yangi ruxsat). Bazadagi jadval bunda
migratsiya + seed talab qilardi, kod esa o'zi bilan birga yetib boradi.
Xodimga biriktirilgani esa — bazada.
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Permission:
    code: str
    # Interfeysda ko'rsatiladigan nom. Frontend i18n kalitlari shu kod
    # bo'yicha tuziladi, bu yerdagi matn — zaxira variant va hujjat.
    label_uz: str
    label_ru: str
    # Guruh: "Xodimlar" ekranida ruxsatlar shu bo'yicha bo'linadi.
    group: str
    # Yangi xodimga sukut bo'yicha beriladimi. Kassir birinchi kunidan
    # sota olishi kerak, lekin narx o'zgartira olmasligi kerak.
    default: bool = False
    # Interfeysda ko'rsatilmaydi, lekin API tekshiradi. Bular boshqa
    # ruxsatlarning tarkibiy qismi (masalan, tovar qo'shish huquqi
    # "Tovarlarni boshqarish" ichida keladi).
    hidden: bool = False


# --- Ruxsatlar ro'yxati -------------------------------------------------------
PERMISSIONS: tuple[Permission, ...] = (
    # Savdo
    Permission("can_sell", "Sotish", "Продажа", "sale", default=True),
    Permission("can_sell_debt", "Nasiyaga sotish", "Продажа в долг", "sale"),
    Permission(
        "can_sell_negative",
        "Qoldiqdan ortiq sotish",
        "Продажа сверх остатка",
        "sale",
    ),
    Permission("can_change_price", "Narxni o'zgartirish", "Менять цену", "sale"),
    Permission("can_manage_returns", "Qaytarishlar", "Возвраты", "sale"),
    Permission("can_manage_sales", "Cheklarni bekor qilish", "Отмена чеков", "sale"),
    # Hisobot
    Permission("can_view_history", "Savdo tarixi", "История продаж", "report"),
    Permission("can_view_statistics", "Statistika", "Статистика", "report"),
    Permission("can_view_profit", "Foydani ko'rish", "Видеть прибыль", "report"),
    Permission(
        "can_view_purchase_price",
        "Tannarxni ko'rish",
        "Видеть закупочную цену",
        "report",
    ),
    Permission(
        "can_view_cash_sales", "Naqd savdoni ko'rish", "Видеть продажи наличными", "report"
    ),
    Permission(
        "can_view_card_sales", "Karta savdosini ko'rish", "Видеть продажи картой", "report"
    ),
    # Ombor
    Permission("can_manage_products", "Tovarlarni boshqarish", "Управление товарами", "stock"),
    Permission("can_manage_categories", "Kategoriyalar", "Категории", "stock"),
    Permission("can_stock_in", "Kirim va hisobdan chiqarish", "Приход и списание", "stock"),
    Permission("can_inventory", "Inventarizatsiya (audit)", "Инвентаризация", "stock"),
    # Moliya va kontragentlar
    Permission("can_manage_customers", "Mijozlar", "Клиенты", "finance"),
    Permission("can_manage_expenses", "Xarajatlar", "Расходы", "finance"),
    # Tizim
    Permission("can_manage_users", "Xodimlar", "Сотрудники", "system"),
    Permission("can_manage_settings", "Sozlamalar", "Настройки", "system"),
    Permission("can_online_shop", "Onlayn do'kon", "Онлайн-магазин", "system"),
    # --- Yashirin: "Tovarlarni boshqarish" ning tarkibiy qismlari ---
    # Interfeysda alohida katakcha yo'q, lekin API har birini alohida
    # tekshiradi. Shu tufayli kelajakda "faqat qo'shsin, o'chirmasin"
    # degan xodim turini kiritish uchun migratsiya kerak bo'lmaydi.
    Permission("can_add_product", "Tovar qo'shish", "Добавление товара", "stock", hidden=True),
    Permission(
        "can_edit_product", "Tovarni tahrirlash", "Изменение товара", "stock", hidden=True
    ),
    Permission(
        "can_delete_product", "Tovarni o'chirish", "Удаление товара", "stock", hidden=True
    ),
    Permission("can_add", "Yozuv qo'shish", "Добавление записи", "system", hidden=True),
    Permission("can_edit", "Yozuvni tahrirlash", "Изменение записи", "system", hidden=True),
    Permission("can_cancel", "Bekor qilish", "Отмена", "system", hidden=True),
)

PERMISSION_CODES: frozenset[str] = frozenset(p.code for p in PERMISSIONS)

# Yashirin ruxsatlar qaysi ko'rinadigan ruxsatdan kelib chiqadi. Xodim
# formasida "Tovarlarni boshqarish" belgilansa, uchala amal ham yoqiladi.
IMPLIED_BY: dict[str, tuple[str, ...]] = {
    "can_manage_products": ("can_add_product", "can_edit_product", "can_delete_product"),
    "can_manage_sales": ("can_cancel",),
    "can_stock_in": ("can_add", "can_edit"),
}


def default_permissions() -> dict[str, bool]:
    """Yangi xodim uchun boshlang'ich ruxsatlar to'plami."""
    return {p.code: p.default for p in PERMISSIONS}


def visible_permissions() -> list[Permission]:
    """Xodim formasida ko'rsatiladigan ruxsatlar."""
    return [p for p in PERMISSIONS if not p.hidden]


def normalize_permissions(raw: dict[str, Any] | None) -> dict[str, bool]:
    """
    Tashqaridan kelgan ruxsatlar lug'atini tozalaydi.

    Uch ish qiladi: notanish kalitlarni tashlaydi (frontend eskirgan
    bo'lishi mumkin), yetishmaganini `False` bilan to'ldiradi, va
    ko'rinadigan ruxsatdan kelib chiqadigan yashirinlarini yoqadi —
    aks holda "Tovarlarni boshqarish" belgilangan xodim tovar qo'sha
    olmay qolardi.
    """
    raw = raw or {}
    result = {p.code: bool(raw.get(p.code, False)) for p in PERMISSIONS}

    for parent, children in IMPLIED_BY.items():
        if result.get(parent):
            for child in children:
                result[child] = True

    return result


def has_permission(user: Any, code: str) -> bool:
    """
    Foydalanuvchida shu ruxsat bormi.

    Egada har doim bor — uning `permissions` maydoni umuman o'qilmaydi.
    """
    if getattr(user, "is_owner", False):
        return True
    perms = getattr(user, "permissions", None) or {}
    return bool(perms.get(code, False))

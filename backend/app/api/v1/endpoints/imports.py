"""Excel orqali tovarlarni import va eksport qilish."""

import io
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.db.session import get_db
from app.models.catalog import Category, Product
from app.schemas.common import BulkResult

router = APIRouter()

# Ustun sarlavhalari → model maydoni. Bir nechta variant qabul qilinadi:
# fayl Excel'da qo'lda tuzilgan bo'lishi mumkin va sarlavha ruscha ham,
# o'zbekcha ham yozilgan bo'lishi mumkin.
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "name": ("nomi", "tovar", "tovar nomi", "название", "наименование", "name"),
    "barcode": ("shtrix", "shtrix-kod", "shtrixkod", "штрихкод", "штрих-код", "barcode"),
    "sku": ("artikul", "артикул", "sku", "kod", "код"),
    "category": ("kategoriya", "категория", "category", "guruh", "группа"),
    "cost_price": ("tannarx", "kelish narxi", "закупка", "закупочная", "cost"),
    "sale_price": ("narx", "sotuv narxi", "цена", "продажа", "price"),
    "stock": ("qoldiq", "miqdor", "остаток", "количество", "stock", "qty"),
    "unit": ("birlik", "olchov", "o'lchov", "единица", "unit"),
    "search_keywords": (
        "tasnif", "sinonimlar", "kalit so'zlar", "синонимы",
        "ключевые слова", "keywords",
    ),
}

EXPORT_HEADERS = [
    "Nomi", "Shtrix-kod", "Artikul", "Kategoriya",
    "Tannarx", "Sotuv narxi", "Qoldiq", "Birlik", "Tasnif",
]


def _normalize_header(value: Any) -> Optional[str]:
    """Ustun sarlavhasini model maydoniga moslaydi."""
    if value is None:
        return None
    text = str(value).strip().lower()
    for field, aliases in COLUMN_ALIASES.items():
        if text in aliases:
            return field
    return None


def _to_decimal(value: Any) -> Decimal:
    """
    Katakdagi qiymatni songa aylantiradi.

    Excel'da narx "12 000,50" yoki "12,000.50" ko'rinishida bo'lishi
    mumkin — probel va vergul tozalanadi. Aylanmasa nol qaytadi:
    bitta buzuq katak butun importni to'xtatmasligi kerak.
    """
    if value is None or value == "":
        return Decimal("0")
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))

    text = str(value).strip().replace(" ", "").replace(" ", "")
    # "12,50" — kasr verguli; "12,000.50" — minglik ajratgich.
    if "," in text and "." in text:
        text = text.replace(",", "")
    else:
        text = text.replace(",", ".")

    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return Decimal("0")


@router.get("/products/template")
async def download_template(
    _: object = Depends(deps.require("can_add_product", "can_manage_products")),
):
    """Import uchun bo'sh shablon — sarlavhalar va bitta namuna qator."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Tovarlar"
    ws.append(EXPORT_HEADERS)
    ws.append(["Coca-Cola 1L", "4780001234567", "CC-1L", "Ichimliklar",
               8000, 12000, 50, "dona", "kola, кока-кола, gazli suv"])

    for i, header in enumerate(EXPORT_HEADERS, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = max(
            14, len(header) + 4
        )

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="tovarlar-shablon.xlsx"'},
    )


@router.get("/products/export")
async def export_products(
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    only_active: bool = True,
):
    """
    Butun katalogni Excel'ga chiqarish.

    Tannarx ustuni `can_view_purchase_price` ruxsatisiz BO'SH qoladi:
    faylni yuklab olish orqali ruxsatni chetlab o'tish mumkin
    bo'lmasligi kerak.
    """
    stmt = (
        select(Product)
        .options(selectinload(Product.category))
        .where(Product.store_id == store.id)
        .order_by(Product.name)
    )
    if only_active:
        stmt = stmt.where(Product.is_active.is_(True))

    products = (await db.execute(stmt)).scalars().all()
    show_cost = deps.can_see_cost(user)

    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Tovarlar"
    ws.append(EXPORT_HEADERS)

    for p in products:
        ws.append([
            p.name,
            p.barcode or "",
            p.sku or "",
            p.category.name if p.category else "",
            float(p.cost_price) if show_cost else "",
            float(p.sale_price),
            float(p.stock),
            p.unit,
            p.search_keywords or "",
        ])

    for i, header in enumerate(EXPORT_HEADERS, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = max(
            14, len(header) + 4
        )

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="tovarlar.xlsx"'},
    )


@router.post("/products", response_model=BulkResult)
async def import_products(
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_add_product", "can_manage_products")),
    file: UploadFile = File(...),
    update_existing: bool = Query(
        default=True, description="Shtrix-kod mos kelsa yangilansinmi"
    ),
    dry_run: bool = Query(
        default=False, description="Faqat tekshirish — bazaga yozilmaydi"
    ),
):
    """
    Excel'dan tovarlarni yuklash.

    Moslashtirish SHTRIX-KOD bo'yicha: u bor va katalogda topilsa,
    tovar yangilanadi (`update_existing`), aks holda yangi tovar
    qo'shiladi. Nom bo'yicha moslashtirilmaydi — "Coca-Cola 1L" va
    "Coca Cola 1 l" bir xil tovar ekanini fayl bo'yicha aniqlab
    bo'lmaydi va bu jimgina dublikat yaratardi.

    `dry_run` — faylni yozmasdan tekshirish: import qilishdan oldin
    nima bo'lishini ko'rish uchun.
    """
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Faqat .xlsx fayl qabul qilinadi",
        )

    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Fayl hajmi 10 MB dan oshmasin",
        )

    from openpyxl import load_workbook

    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Faylni o'qib bo'lmadi. U haqiqiy Excel fayl ekaniga ishonch hosil qiling.",
        )

    ws = wb.active
    rows = ws.iter_rows(values_only=True)

    try:
        header_row = next(rows)
    except StopIteration:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Fayl bo'sh"
        )

    columns = {}
    for index, cell in enumerate(header_row):
        field = _normalize_header(cell)
        if field:
            columns[field] = index

    if "name" not in columns:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "«Nomi» ustuni topilmadi. Shablonni yuklab olib, "
                "sarlavhalarni o'zgartirmang."
            ),
        )

    # Mavjud tovarlar va kategoriyalar — bir marta o'qiladi. Har qator
    # uchun alohida so'rov ming qatorli faylda ming so'rov bo'lardi.
    existing_products = {
        p.barcode: p
        for p in (
            await db.execute(
                select(Product).where(
                    Product.store_id == store.id, Product.barcode.is_not(None)
                )
            )
        ).scalars().all()
        if p.barcode
    }
    categories = {
        c.name.lower(): c
        for c in (
            await db.execute(select(Category).where(Category.store_id == store.id))
        ).scalars().all()
    }

    result = BulkResult()
    seen_barcodes: set[str] = set()

    for line_no, row in enumerate(rows, start=2):
        if row is None or all(cell is None or cell == "" for cell in row):
            continue

        def cell(field: str):
            index = columns.get(field)
            return row[index] if index is not None and index < len(row) else None

        name = str(cell("name") or "").strip()
        if not name:
            result.skipped += 1
            continue

        barcode = str(cell("barcode") or "").strip() or None

        # Fayl ichidagi takror — birinchisi olinadi, qolgani o'tkazib
        # yuboriladi. Aks holda bitta importda unique cheklovga urilardi.
        if barcode and barcode in seen_barcodes:
            result.skipped += 1
            result.errors.append(f"{line_no}-qator: «{barcode}» kodi faylda takrorlangan")
            continue
        if barcode:
            seen_barcodes.add(barcode)

        category = None
        category_name = str(cell("category") or "").strip()
        if category_name:
            category = categories.get(category_name.lower())
            if category is None:
                category = Category(store_id=store.id, name=category_name)
                db.add(category)
                categories[category_name.lower()] = category

        values = {
            "name": name,
            "barcode": barcode,
            "sku": str(cell("sku") or "").strip() or None,
            "cost_price": _to_decimal(cell("cost_price")),
            "sale_price": _to_decimal(cell("sale_price")),
            "unit": str(cell("unit") or "dona").strip() or "dona",
            "search_keywords": str(cell("search_keywords") or "").strip() or None,
        }

        target = existing_products.get(barcode) if barcode else None

        if target is not None:
            if not update_existing:
                result.skipped += 1
                continue
            for field, value in values.items():
                # Bo'sh kataklar mavjud qiymatni O'CHIRMAYDI: faqat
                # narxni yangilash uchun tuzilgan fayl tovar nomini
                # yo'qotmasligi kerak.
                if value not in (None, "", Decimal("0")) or field == "name":
                    setattr(target, field, value)
            if category is not None:
                target.category = category
            # Qoldiq import orqali O'ZGARMAYDI: u hujjatlar bilan
            # boshqariladi. Boshlang'ich qoldiq faqat yangi tovarda.
            result.updated += 1
        else:
            product = Product(
                store_id=store.id,
                stock=_to_decimal(cell("stock")),
                **values,
            )
            if category is not None:
                product.category = category
            db.add(product)
            if barcode:
                existing_products[barcode] = product
            result.created += 1

    wb.close()

    if dry_run:
        await db.rollback()
        result.errors.insert(0, "Tekshiruv rejimi — o'zgarishlar saqlanmadi")
        return result

    await db.commit()
    return result

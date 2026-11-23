"""Tovarlar."""

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.core.config import settings
from app.core.permissions import has_permission
from app.core.search_text import build_search_text
from app.db.session import get_db
from app.models.catalog import Category, Product
from app.models.sale import SaleItem
from app.schemas.catalog import (
    ProductBrief,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    SmartSearchHit,
    SmartSearchIn,
    SmartSearchOut,
    StockAdjust,
    VoiceBatchIn,
    VoiceBatchItem,
    VoiceBatchOut,
)
from app.schemas.common import Message, Page
from app.services import search as search_service
from app.services import stock as stock_service

router = APIRouter()

# Ro'yxatdagi noaniq qidiruv chegarasi (`strict_word_similarity` — butun
# so'zlar bo'yicha). Bu yerda natija alifbo bo'yicha tartiblanadi, moslik
# bo'yicha emas, shuning uchun kuchsiz o'xshashliklar («ruchka» →
# «bu-lochka») ro'yxatni ifloslantirmasligi kerak.
LIST_FUZZY_SCORE = 0.35


def _to_out(product: Product, *, show_cost: bool, store_threshold: Decimal) -> ProductOut:
    """
    Model → javob sxemasi.

    Tannarx ruxsatga qarab kesiladi. Maydonni butunlay olib tashlash
    emas, NULL qilish: frontend bitta javob shakliga tayanadi va
    "maydon bormi?" degan tekshiruv o'rniga "qiymati bormi?" ni
    tekshiradi.
    """
    return ProductOut(
        id=product.id,
        name=product.name,
        category_id=product.category_id,
        category_name=product.category.name if product.category else None,
        barcode=product.barcode,
        sku=product.sku,
        description=product.description,
        search_keywords=product.search_keywords,
        image_path=product.image_path,
        cost_price=product.cost_price if show_cost else None,
        sale_price=product.sale_price,
        wholesale_price=product.wholesale_price,
        wholesale_min_qty=product.wholesale_min_qty,
        stock=product.stock,
        unit=product.unit,
        allow_fractional=product.allow_fractional,
        low_stock_threshold=product.low_stock_threshold,
        is_low_stock=stock_service.is_low_stock(product, store_threshold),
        is_favorite=product.is_favorite,
        is_active=product.is_active,
        shop_visible=product.shop_visible,
        shop_discount_percent=product.shop_discount_percent,
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


@router.get("", response_model=Page[ProductOut])
async def list_products(
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    q: Optional[str] = Query(default=None, description="Nom, shtrix-kod yoki artikul"),
    category_id: Optional[int] = None,
    only_active: bool = True,
    only_favorite: bool = False,
    low_stock: bool = Query(default=False, description="Faqat tugayotganlar"),
    out_of_stock: bool = Query(default=False, description="Faqat qoldig'i yo'qlar"),
    sort: str = Query(default="name", pattern="^(name|price|stock|created|-name|-price|-stock|-created)$"),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=500),
):
    """Tovarlar ro'yxati — filtr va qidiruv bilan."""
    stmt = (
        select(Product)
        .options(selectinload(Product.category))
        .where(Product.store_id == store.id)
    )

    if only_active:
        stmt = stmt.where(Product.is_active.is_(True))
    if only_favorite:
        stmt = stmt.where(Product.is_favorite.is_(True))
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)

    if q:
        term = f"%{q.strip()}%"
        # Shtrix-kod bo'yicha aniq moslik ham qidiriladi: skaner to'liq
        # kodni yuboradi va u ro'yxatning boshida chiqishi kerak.
        conditions = [
            Product.name.ilike(term),
            Product.barcode.ilike(term),
            Product.sku.ilike(term),
        ]
        # Normallashtirilgan matn bo'yicha: tasnif, kirill/lotin
        # («ручка» → «Ruchka»), tutuq belgisi farqi, imlo xatosi.
        # Qisqa so'rovda o'chiq: «ko» normallashgan matnning yarmida
        # uchraydi, 2–3 harfli trigrammalar esa deyarli hamma narsaga
        # «o'xshaydi». Faqat raqamli so'rov — shtrix-kod, unga noaniq
        # moslik kerak emas.
        norm = build_search_text(q)
        if len(norm) >= 3:
            conditions.append(Product.search_text.ilike(f"%{norm}%"))
        if len(norm) >= 4 and any(ch.isalpha() for ch in norm):
            conditions.append(
                func.strict_word_similarity(norm, Product.search_text) >= LIST_FUZZY_SCORE
            )
        stmt = stmt.where(or_(*conditions))

    if out_of_stock:
        stmt = stmt.where(Product.stock <= 0)
    elif low_stock:
        # Tovarning o'z chegarasi bo'lsa o'shanisi, bo'lmasa do'konniki.
        threshold = func.coalesce(Product.low_stock_threshold, store.low_stock_threshold)
        stmt = stmt.where(Product.stock <= threshold)

    order_map = {
        "name": Product.name.asc(),
        "-name": Product.name.desc(),
        "price": Product.sale_price.asc(),
        "-price": Product.sale_price.desc(),
        "stock": Product.stock.asc(),
        "-stock": Product.stock.desc(),
        "created": Product.created_at.asc(),
        "-created": Product.created_at.desc(),
    }
    stmt = stmt.order_by(order_map[sort])

    total = await db.scalar(
        select(func.count()).select_from(stmt.subquery())
    )
    result = await db.execute(stmt.offset((page - 1) * size).limit(size))
    products = result.scalars().all()

    show_cost = deps.can_see_cost(user)
    return Page[ProductOut](
        items=[
            _to_out(p, show_cost=show_cost, store_threshold=store.low_stock_threshold)
            for p in products
        ],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.get("/pos", response_model=list[ProductBrief])
async def pos_catalog(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell")),
):
    """
    Kassa uchun butun katalog — bitta so'rovda, qisqartirilgan ko'rinishda.

    Sahifalanmaydi ATAYLAB: kassa tovarni mahalliy qidiradi, chunki har
    bir harf uchun serverga borish sekin va tarmoq uzilganda ishlamaydi.
    Odatiy do'konda bir necha ming tovar bo'ladi — bu bir necha yuz
    kilobayt, bir marta yuklashga arziydi.
    """
    result = await db.execute(
        select(Product)
        .where(Product.store_id == store.id, Product.is_active.is_(True))
        .order_by(Product.is_favorite.desc(), Product.name.asc())
    )
    return [ProductBrief.model_validate(p) for p in result.scalars().all()]


@router.post("/smart-search", response_model=SmartSearchOut)
async def smart_search(
    payload: SmartSearchIn,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell")),
):
    """
    Aqlli qidiruv — kassadagi ovozli qidiruv uchun.

    Nom va tasnif bo'yicha, imlo xatosiga chidamli. Matndan miqdor
    ajratiladi («uchta qizil ruchka» → 3 dona «qizil ruchka»). Javobdagi
    `match` kassaga nima qilishni aytadi: `single` — savatga qo'shish,
    `multiple` — tanlash oynasi, `none` — topilmadi.

    POST, GET emas: bir nechta variant yuboriladi, va ular URL'da
    kirillcha matn bilan juda uzun bo'lib ketardi.
    """
    result = await search_service.smart_search(
        db, store.id, payload.transcripts, payload.limit
    )
    return SmartSearchOut(
        transcript=result.transcript,
        query=result.query,
        quantity=result.quantity,
        match=result.match,
        items=[
            SmartSearchHit(
                **ProductBrief.model_validate(product).model_dump(), score=score
            )
            for product, score in result.hits
        ],
    )


# Servis holati → API holati.
_BATCH_STATUS = {
    "single": "exact_match",
    "multiple": "multiple_matches",
    "none": "not_found",
}


@router.post("/voice-batch-search", response_model=VoiceBatchOut)
async def voice_batch_search(
    payload: VoiceBatchIn,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_sell")),
):
    """
    Ro'yxatni ovoz bilan aytish — bir nechta tovar birdaniga.

    Matn bog'lovchilar («va», «keyin», «и»), vergullar va sonlar bo'yicha
    tovar iboralariga bo'linadi; har biri `/smart-search` bilan bir xil
    qidiriladi va miqdori ajratiladi. Har bir tovar uchun holat:
    `exact_match`, `multiple_matches` yoki `not_found`.

    Savatga hech narsa yozilmaydi — savat brauzerda, qaror kassada.
    """
    result = await search_service.batch_search(
        db, store.id, payload.transcripts, payload.limit
    )
    return VoiceBatchOut(
        transcript=result.transcript,
        results=[
            VoiceBatchItem(
                text=item.transcript,
                query=item.query,
                quantity=item.quantity,
                status=_BATCH_STATUS[item.match],
                items=[
                    SmartSearchHit(
                        **ProductBrief.model_validate(product).model_dump(), score=score
                    )
                    for product, score in item.hits
                ],
            )
            for item in result.items
        ],
    )


@router.get("/barcode/{code}", response_model=ProductOut)
async def find_by_barcode(
    code: str,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
):
    """Shtrix-kod bo'yicha aniq izlash — skaner uchun."""
    result = await db.execute(
        select(Product)
        .options(selectinload(Product.category))
        .where(Product.store_id == store.id, Product.barcode == code.strip())
    )
    product = result.scalars().first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"«{code}» kodli tovar topilmadi",
        )
    return _to_out(
        product,
        show_cost=deps.can_see_cost(user),
        store_threshold=store.low_stock_threshold,
    )


@router.get("/{product_id}", response_model=ProductOut)
async def get_product(
    product_id: int,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
):
    product = await _get_owned(db, store.id, product_id)
    return _to_out(
        product,
        show_cost=deps.can_see_cost(user),
        store_threshold=store.low_stock_threshold,
    )


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_add_product", "can_manage_products")),
):
    """Yangi tovar."""
    await _check_barcode_free(db, store.id, payload.barcode, exclude_id=None)
    await _check_product_limit(db, store)

    if payload.category_id is not None:
        await _check_category(db, store.id, payload.category_id)

    data = payload.model_dump()
    initial_stock = data.pop("stock", Decimal("0"))

    product = Product(store_id=store.id, stock=initial_stock, **data)
    db.add(product)
    await db.commit()
    await db.refresh(product, ["category"])

    return _to_out(
        product,
        show_cost=deps.can_see_cost(user),
        store_threshold=store.low_stock_threshold,
    )


@router.patch("/{product_id}", response_model=ProductOut)
async def update_product(
    product_id: int,
    payload: ProductUpdate,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_edit_product", "can_manage_products")),
):
    """Tovarni tahrirlash. Qoldiq bu yerda o'zgarmaydi — faqat hujjat orqali."""
    product = await _get_owned(db, store.id, product_id)
    data = payload.model_dump(exclude_unset=True)

    if "barcode" in data:
        barcode = (data["barcode"] or "").strip() or None
        data["barcode"] = barcode
        await _check_barcode_free(db, store.id, barcode, exclude_id=product.id)

    if data.get("category_id") is not None:
        await _check_category(db, store.id, data["category_id"])

    # Narxni o'zgartirish alohida ruxsat talab qiladi: tovarni tahrirlay
    # oladigan xodim narxni tushirib sotib yuborishi mumkin bo'lmasin.
    price_fields = {"sale_price", "wholesale_price", "cost_price"}
    if price_fields & data.keys() and not has_permission(user, "can_change_price"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Narxni o'zgartirish huquqingiz yo'q",
        )

    for field, value in data.items():
        setattr(product, field, value)

    await db.commit()
    await db.refresh(product, ["category"])

    return _to_out(
        product,
        show_cost=deps.can_see_cost(user),
        store_threshold=store.low_stock_threshold,
    )


@router.post("/{product_id}/favorite", response_model=ProductOut)
async def toggle_favorite(
    product_id: int,
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
):
    """
    Sevimlilarga qo'shish/olib tashlash.

    Alohida ruxsat talab qilinmaydi: bu kassa ekranining ko'rinishi,
    ma'lumot emas. Kassir kunda yuz marta bosadigan tovarni o'zi
    yuqoriga chiqara olishi kerak.
    """
    product = await _get_owned(db, store.id, product_id)
    product.is_favorite = not product.is_favorite
    await db.commit()
    await db.refresh(product, ["category"])
    return _to_out(
        product,
        show_cost=deps.can_see_cost(user),
        store_threshold=store.low_stock_threshold,
    )


@router.post("/{product_id}/stock", response_model=ProductOut)
async def adjust_stock(
    product_id: int,
    payload: StockAdjust,
    owner: deps.CurrentOwner,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
):
    """
    Qoldiqni to'g'ridan-to'g'ri tuzatish — faqat do'kon egasi.

    Odatiy yo'l — kirim yoki audit hujjati. Bu zaxira variant, shuning
    uchun xodimga berilmaydi va sabab majburiy.
    """
    products = await stock_service.lock_products(db, store.id, [product_id])
    product = products[product_id]
    product.stock = payload.stock
    await db.commit()
    await db.refresh(product, ["category"])
    return _to_out(product, show_cost=True, store_threshold=store.low_stock_threshold)


@router.delete("/{product_id}", response_model=Message)
async def delete_product(
    product_id: int,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_delete_product", "can_manage_products")),
):
    """
    Tovarni o'chirish.

    Sotilgan tovar O'CHIRILMAYDI, arxivga olinadi (`is_active=False`):
    cheklarda uning nomi ko'chirib yozilgan bo'lsa ham, hisobotlardagi
    bog'lanish uzilib qolmasligi kerak.
    """
    product = await _get_owned(db, store.id, product_id)

    sold = await db.scalar(
        select(func.count()).select_from(SaleItem).where(SaleItem.product_id == product.id)
    )

    if sold:
        product.is_active = False
        await db.commit()
        return Message(
            detail=(
                f"«{product.name}» sotuvda qatnashgani uchun arxivga olindi "
                f"(hisobotlar saqlanib qoladi)"
            )
        )

    await db.delete(product)
    await db.commit()
    return Message(detail=f"«{product.name}» o'chirildi")


# --- Yordamchilar -------------------------------------------------------------
async def _get_owned(db: AsyncSession, store_id: int, product_id: int) -> Product:
    result = await db.execute(
        select(Product)
        .options(selectinload(Product.category))
        .where(Product.id == product_id, Product.store_id == store_id)
    )
    product = result.scalars().first()
    if not product:
        raise HTTPException(status_code=404, detail="Tovar topilmadi")
    return product


async def _check_barcode_free(
    db: AsyncSession, store_id: int, barcode: Optional[str], exclude_id: Optional[int]
) -> None:
    """
    Shtrix-kod band emasligini tekshiradi.

    Bazadagi UNIQUE cheklov ham bor, lekin u xatoni tushunarsiz
    matn bilan qaytaradi. Bu yerda tovar nomi bilan aniq javob beriladi.
    """
    if not barcode:
        return
    stmt = select(Product).where(
        Product.store_id == store_id, Product.barcode == barcode
    )
    if exclude_id:
        stmt = stmt.where(Product.id != exclude_id)
    existing = (await db.execute(stmt)).scalars().first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"«{barcode}» shtrix-kodi «{existing.name}» tovariga biriktirilgan",
        )


async def _check_category(db: AsyncSession, store_id: int, category_id: int) -> None:
    category = await db.get(Category, category_id)
    if not category or category.store_id != store_id:
        raise HTTPException(status_code=404, detail="Kategoriya topilmadi")


async def _check_product_limit(db: AsyncSession, store) -> None:
    """Bepul rejadagi tovarlar soni chegarasi."""
    if store.is_premium:
        return
    count = await db.scalar(
        select(func.count()).select_from(Product).where(Product.store_id == store.id)
    )
    if int(count or 0) >= settings.FREE_PLAN_MAX_PRODUCTS:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Bepul rejada {settings.FREE_PLAN_MAX_PRODUCTS} tagacha tovar "
                f"mumkin. Cheklovni olib tashlash uchun tarifni faollashtiring."
            ),
        )

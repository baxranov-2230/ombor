"""Shtrix-kod yorliqlari: kod chiqarish va rasm generatsiyasi."""

import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import deps
from app.db.session import get_db
from app.models.catalog import Product
from app.schemas.common import Message

router = APIRouter()

# Ichki kodlar uchun prefiks. EAN-13 standartida 20–29 bilan
# boshlanadigan kodlar "do'kon ichki foydalanishi uchun" deb ajratilgan —
# ular hech qanday ishlab chiqaruvchining kodi bilan to'qnashmaydi.
INTERNAL_PREFIX = "20"


def ean13_checksum(digits12: str) -> str:
    """
    EAN-13 nazorat raqami.

    Toq o'rindagi raqamlar 1 ga, juftlari 3 ga ko'paytiriladi;
    yig'indini 10 gacha to'ldiruvchi son — nazorat raqami. Skaner
    aynan shuni tekshiradi, noto'g'ri bo'lsa kodni umuman o'qimaydi.
    """
    total = sum(
        int(d) * (3 if i % 2 else 1) for i, d in enumerate(digits12)
    )
    return str((10 - total % 10) % 10)


def make_internal_barcode(product_id: int) -> str:
    """
    Tovar uchun ichki EAN-13 kod.

    Tovar identifikatoridan tuziladi — shu tufayli takrorlanmasligi
    kafolatlangan va qayta chiqarilganda o'sha kodning o'zi chiqadi.
    """
    body = f"{INTERNAL_PREFIX}{product_id:010d}"[:12]
    return body + ean13_checksum(body)


@router.post("/issue", response_model=list[dict])
async def issue_barcodes(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_edit_product", "can_manage_products")),
    product_ids: list[int] = Query(default=[]),
):
    """
    Shtrix-kodi yo'q tovarlarga ichki kod berish.

    Bozordan olingan tovarda ko'pincha kod bo'lmaydi — yorliq chop
    etish uchun avval kod berilishi kerak. Kodi bor tovarlar
    o'tkazib yuboriladi: mavjud kodni almashtirish eski yorliqlarni
    yaroqsiz qilardi.
    """
    if not product_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Tovarlar tanlanmagan",
        )

    products = (
        await db.execute(
            select(Product).where(
                Product.store_id == store.id, Product.id.in_(product_ids)
            )
        )
    ).scalars().all()

    issued = []
    for product in products:
        if product.barcode:
            continue
        product.barcode = make_internal_barcode(product.id)
        issued.append({"product_id": product.id, "name": product.name,
                       "barcode": product.barcode})

    await db.commit()
    return issued


@router.get("/render/{code}")
async def render_barcode(
    code: str,
    _: deps.CurrentUser,
    symbology: str = Query(default="ean13", pattern="^(ean13|code128)$"),
):
    """
    Shtrix-kod rasmini SVG ko'rinishida qaytaradi.

    SVG (PNG emas): yorliq har xil o'lchamda chop etiladi va vektor
    har qanday DPI da aniq chiqadi. Brauzer uni to'g'ridan-to'g'ri
    chop etish sahifasiga qo'ya oladi.
    """
    try:
        import barcode
        from barcode.writer import SVGWriter
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Shtrix-kod kutubxonasi o'rnatilmagan (python-barcode)",
        )

    cleaned = "".join(ch for ch in code if ch.isalnum())
    if not cleaned:
        raise HTTPException(status_code=422, detail="Kod bo'sh")

    try:
        if symbology == "ean13":
            # EAN-13 uchun 12 raqam beriladi, 13-chisini kutubxona
            # o'zi hisoblaydi. To'liq 13 kelsa — oxirgisini kesamiz.
            digits = "".join(ch for ch in cleaned if ch.isdigit())
            if len(digits) < 12:
                raise ValueError("EAN-13 uchun kamida 12 raqam kerak")
            generator = barcode.get("ean13", digits[:12], writer=SVGWriter())
        else:
            generator = barcode.get("code128", cleaned, writer=SVGWriter())

        buffer = io.BytesIO()
        generator.write(buffer, options={"module_height": 12.0, "font_size": 8})
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Kodni chizib bo'lmadi: {exc}",
        )

    return Response(
        content=buffer.getvalue(),
        media_type="image/svg+xml",
        headers={"Cache-Control": "public, max-age=86400"},
    )

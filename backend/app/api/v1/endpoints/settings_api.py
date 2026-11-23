"""Do'kon sozlamalari, profil, bildirishnomalar va fayl yuklash."""

import secrets
from pathlib import Path
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import deps
from app.core.config import settings as cfg
from app.core.security import verify_password
from app.db.session import get_db
from app.models.shop import Notification
from app.models.user import User
from app.schemas.common import Message, Page
from app.schemas.shop import NotificationOut
from app.schemas.team import (
    OwnerEmailChange,
    ProfileUpdate,
    ShopSettingsUpdate,
    StoreOut,
    StoreUpdate,
)

router = APIRouter()

# Ruxsat etilgan rasm turlari. Ro'yxat qat'iy: yuklangan fayl brauzerda
# ochiladi, va SVG ichida skript bo'lishi mumkin — shuning uchun u yo'q.
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_IMAGE_BYTES = 8 * 1024 * 1024


# --- Do'kon -------------------------------------------------------------------
@router.get("/store", response_model=StoreOut)
async def get_store(store: deps.CurrentStore):
    return StoreOut.model_validate(store)


@router.patch("/store", response_model=StoreOut)
async def update_store(
    payload: StoreUpdate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_manage_settings")),
):
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(store, field, value)
    await db.commit()
    await db.refresh(store)
    return StoreOut.model_validate(store)


@router.patch("/shop", response_model=StoreOut)
async def update_shop(
    payload: ShopSettingsUpdate,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_online_shop")),
):
    """
    Onlayn do'kon sozlamalari.

    `shop_slug` butun tizimda yagona — u ochiq havolaning bir qismi
    (`/shop/<slug>`), va ikkita do'kon bir xil manzilda tura olmaydi.
    """
    data = payload.model_dump(exclude_unset=True)

    slug = data.get("shop_slug")
    if slug:
        existing = (
            await db.execute(
                select(func.count())
                .select_from(type(store))
                .where(type(store).shop_slug == slug, type(store).id != store.id)
            )
        ).scalar_one()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"«{slug}» manzili band. Boshqasini tanlang.",
            )

    for field, value in data.items():
        setattr(store, field, value)

    await db.commit()
    await db.refresh(store)
    return StoreOut.model_validate(store)


# --- Profil -------------------------------------------------------------------
@router.patch("/profile", response_model=Message)
async def update_profile(
    payload: ProfileUpdate,
    user: deps.CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """O'z profilini tahrirlash — har qanday foydalanuvchi uchun."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    await db.commit()
    return Message(detail="Profil yangilandi")


@router.post("/profile/email", response_model=Message)
async def change_email(
    payload: OwnerEmailChange,
    owner: deps.CurrentOwner,
    db: AsyncSession = Depends(get_db),
):
    """
    Emailni almashtirish.

    Joriy parol so'raladi: email — hisobga kirish yo'li, va ochiq
    qolgan seans orqali uni almashtirib, keyin "parolni tiklash" bilan
    hisobni butunlay egallab olish mumkin bo'lmasligi kerak.
    """
    if not owner.hashed_password or not verify_password(
        payload.current_password, owner.hashed_password
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Parol noto'g'ri"
        )

    new_email = payload.new_email.lower().strip()
    existing = (
        await db.execute(select(User).where(User.email == new_email))
    ).scalars().first()
    if existing and existing.id != owner.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu email boshqa hisobga biriktirilgan",
        )

    owner.email = new_email
    # Yangi manzil hali tasdiqlanmagan — keyingi kirishda kod so'raladi.
    owner.email_verified = False
    await db.commit()
    return Message(
        detail="Email o'zgartirildi. Yangi manzilni tasdiqlash uchun kod so'rang."
    )


# --- Bildirishnomalar ---------------------------------------------------------
@router.get("/notifications", response_model=Page[NotificationOut])
async def list_notifications(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    only_unread: bool = False,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=30, ge=1, le=100),
):
    stmt = select(Notification).where(Notification.store_id == store.id)
    if only_unread:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc())

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (
        (await db.execute(stmt.offset((page - 1) * size).limit(size))).scalars().all()
    )
    return Page[NotificationOut](
        items=[NotificationOut.model_validate(n) for n in rows],
        total=int(total or 0),
        page=page,
        size=size,
    )


@router.post("/notifications/read", response_model=Message)
async def mark_read(
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    notification_id: Optional[int] = None,
):
    """
    O'qilgan deb belgilash.

    `notification_id` berilmasa — hammasi. Bildirishnoma do'konga
    tegishli (foydalanuvchiga emas): kassada "men o'qidim" degani
    "hammamiz ko'rdik" degani.
    """
    from datetime import datetime, timezone

    stmt = (
        Notification.__table__.update()
        .where(
            Notification.store_id == store.id, Notification.is_read.is_(False)
        )
        .values(is_read=True, read_at=datetime.now(timezone.utc))
    )
    if notification_id is not None:
        stmt = stmt.where(Notification.id == notification_id)

    await db.execute(stmt)
    await db.commit()
    return Message(detail="O'qilgan deb belgilandi")


# --- Fayl yuklash -------------------------------------------------------------
@router.post("/upload", response_model=dict)
async def upload_image(
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    file: UploadFile = File(...),
):
    """
    Rasm yuklash (tovar, banner, logotip).

    Fayl nomi SERVERDA generatsiya qilinadi — foydalanuvchi bergan nom
    ishlatilmaydi: unda `../` bo'lishi mumkin va u papkadan chiqib
    ketishga imkon berardi. Kengaytma esa MIME turidan olinadi.
    """
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Faqat JPG, PNG yoki WebP rasm yuklash mumkin",
        )

    data = await file.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Rasm hajmi {MAX_IMAGE_BYTES // 1024 // 1024} MB dan oshmasin",
        )

    ext = ALLOWED_IMAGE_TYPES[file.content_type]
    name = f"{secrets.token_hex(16)}{ext}"

    # Har bir do'konning fayllari o'z papkasida: bittasini o'chirish
    # boshqasiga tegmasligi va zaxira nusxa olish oson bo'lishi uchun.
    folder = Path(cfg.UPLOAD_DIR) / str(store.id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name

    _write_resized(path, data, file.content_type)

    url = f"/uploads/{store.id}/{name}"
    return {"path": url, "url": url, "size": path.stat().st_size}


def _write_resized(path: Path, data: bytes, content_type: str) -> None:
    """
    Rasmni saqlaydi, kerak bo'lsa kichraytiradi.

    Katalogda 4 MB original kerak emas — kassa uni gridda 200px qilib
    ko'rsatadi. Pillow yo'q bo'lsa fayl o'zgarishsiz yoziladi: rasm
    yuklash imkoniyati kutubxona sababli butunlay yo'qolmasligi kerak.
    """
    try:
        import io

        from PIL import Image

        image = Image.open(io.BytesIO(data))
        image.thumbnail((cfg.IMAGE_MAX_SIDE, cfg.IMAGE_MAX_SIDE))

        # PNG shaffofligini JPEG saqlay olmaydi — RGB'ga o'tkazamiz.
        if content_type == "image/jpeg" and image.mode in ("RGBA", "P"):
            image = image.convert("RGB")

        image.save(path)
    except Exception:
        path.write_bytes(data)

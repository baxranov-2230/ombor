"""
So'rov bog'liqliklari: kim so'rayapti, qaysi do'kondan, nimaga haqli.

Asosiy g'oya: endpoint HECH QACHON `store_id` ni mijozdan olmaydi. U
tokendan chiqadi va har bir so'rovda `deps.get_store_id` orqali
beriladi. Shu tufayli "boshqa do'konning tovarini so'rash" degan hujum
turi umuman mavjud emas — parametr yo'q, demak uni almashtirib ham
bo'lmaydi.
"""

from typing import Annotated, Optional

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.jwt import TOKEN_TYPE_ACCESS, decode_token
from app.core.permissions import has_permission
from app.db.session import get_db
from app.models.store import Store
from app.models.user import User
from app.schemas.auth import TokenPayload

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"/rest{settings.API_V1_STR}/auth/login", auto_error=False
)

CREDENTIALS_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Kirish ma'lumotlari tasdiqlanmadi",
    headers={"WWW-Authenticate": "Bearer"},
)


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    token: Optional[str] = Depends(reusable_oauth2),
) -> User:
    """Tizimga kirgan foydalanuvchi (ega yoki xodim)."""
    if not token:
        raise CREDENTIALS_ERROR

    try:
        payload = decode_token(token)
        token_data = TokenPayload(**payload)
    except (JWTError, ValidationError):
        raise CREDENTIALS_ERROR

    # Refresh tokenni access o'rniga ishlatib bo'lmasligi kerak: ikkalasi
    # bir xil kalit bilan imzolanadi, farqi faqat shu maydonda.
    if token_data.type != TOKEN_TYPE_ACCESS or not token_data.sub:
        raise CREDENTIALS_ERROR

    result = await db.execute(
        select(User)
        .options(selectinload(User.store))
        .where(User.id == int(token_data.sub))
    )
    user = result.scalars().first()

    if not user or not user.is_active:
        raise CREDENTIALS_ERROR

    # Do'kon bloklangan bo'lsa (to'lov qilinmagan, qoida buzilgan) —
    # hech kim, ega ham kira olmaydi.
    if not user.store or not user.store.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Do'kon faol emas. Administratorga murojaat qiling.",
        )

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_current_owner(user: CurrentUser) -> User:
    """Faqat do'kon egasi bajara oladigan amallar uchun."""
    if not user.is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu amalni faqat do'kon egasi bajara oladi",
        )
    return user


CurrentOwner = Annotated[User, Depends(get_current_owner)]


async def get_current_superadmin(user: CurrentUser) -> User:
    """Asosiy admin: quyi do'konlarni yaratish va boshqarish."""
    if not user.is_superadmin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu amalni faqat asosiy admin bajara oladi",
        )
    return user


CurrentSuperadmin = Annotated[User, Depends(get_current_superadmin)]


async def get_store_id(user: CurrentUser) -> int:
    """
    Joriy do'kon identifikatori.

    Har bir so'rovdagi filtr shundan olinadi. URL yoki tanadan
    kelmaydi — aynan shu narsa do'konlarni bir-biridan ajratib turadi.
    """
    return user.store_id


StoreId = Annotated[int, Depends(get_store_id)]


async def get_store(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> Store:
    """Do'konning to'liq yozuvi (sozlamalar kerak bo'lganda)."""
    if user.store:
        return user.store
    result = await db.execute(select(Store).where(Store.id == user.store_id))
    store = result.scalars().first()
    if not store:
        raise HTTPException(status_code=404, detail="Do'kon topilmadi")
    return store


CurrentStore = Annotated[Store, Depends(get_store)]


def require(*codes: str):
    """
    Ruxsat talab qiluvchi bog'liqlik.

    Ishlatilishi:

        @router.post("/", dependencies=[Depends(require("can_add_product"))])

    Bir nechta kod berilsa, ULARDAN BITTASI yetarli (OR). Sabab: bitta
    ekranga ikki xil yo'ldan kelish mumkin — masalan, tovar ro'yxatini
    ham sotuvchi, ham omborchi ko'radi.
    """

    async def checker(user: CurrentUser) -> User:
        if any(has_permission(user, code) for code in codes):
            return user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu amal uchun ruxsatingiz yo'q",
        )

    return checker


def require_premium(feature: str = ""):
    """
    Pullik imkoniyat.

    Sinov muddati ham o'tadi — yangi do'kon hamma narsani ko'rib
    chiqmasa, nimaga pul to'layotganini bilmaydi.
    """

    async def checker(store: CurrentStore) -> Store:
        if not store.is_premium:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=(
                    f"«{feature}» — pullik imkoniyat. Tarifni faollashtiring."
                    if feature
                    else "Bu imkoniyat pullik tarifda mavjud."
                ),
            )
        return store

    return checker


# --- Ma'lumotni ruxsatga qarab kesish ----------------------------------------
def can_see_cost(user: User) -> bool:
    """Tannarx va foydani ko'rish huquqi."""
    return has_permission(user, "can_view_purchase_price")


def can_see_profit(user: User) -> bool:
    return has_permission(user, "can_view_profit")


async def client_meta(
    request: Request,
    x_device_uid: Annotated[Optional[str], Header(alias="X-Device-Uid")] = None,
    x_app_version: Annotated[Optional[str], Header(alias="X-App-Version")] = None,
) -> dict:
    """
    Mijoz haqidagi texnik ma'lumot: qurilma, versiya, IP.

    Kirishda qurilmani ro'yxatga olish va "eskirgan versiya" tekshiruvi
    uchun kerak.
    """
    # X-Forwarded-For nginx ortida turgani uchun — birinchi manzil
    # haqiqiy mijozniki.
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (
        request.client.host if request.client else None
    )
    return {
        "device_uid": x_device_uid,
        "app_version": x_app_version,
        "user_agent": request.headers.get("user-agent"),
        "ip": ip,
    }


ClientMeta = Annotated[dict, Depends(client_meta)]

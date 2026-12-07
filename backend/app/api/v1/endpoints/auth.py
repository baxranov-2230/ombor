"""Kirish, ro'yxatdan o'tish, parol tiklash."""

from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from jose import JWTError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import deps
from app.core.config import settings
from app.core.jwt import TOKEN_TYPE_REFRESH, decode_token
from app.core.permissions import default_permissions, normalize_permissions
from app.core.store_types import get_store_type, serialize_unit, units_for
from app.core.security import (
    generate_referral_code,
    get_password_hash,
    verify_password,
)
from app.db.session import get_db
from app.models.store import Store
from app.models.user import OtpCode, RefreshToken, User
from app.schemas.auth import (
    CurrentUser as CurrentUserSchema,
    KeyLoginRequest,
    LoginRequest,
    OtpIssued,
    OtpResendRequest,
    OtpVerifyRequest,
    PasswordChangeRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RegisterRequest,
    ResetTokenResponse,
    StoreBrief,
    Token,
)
from app.schemas.common import Message
from app.services import auth as auth_service

router = APIRouter()


# --- Ro'yxatdan o'tish --------------------------------------------------------
@router.post("/register", response_model=OtpIssued, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Yangi do'kon ochish.

    Do'kon va ega DARHOL yaratiladi, lekin `email_verified=False` bilan:
    kirish uchun emailni tasdiqlash kerak. Muqobil yo'l — tasdiqlangunча
    hech narsa yaratmaslik — kodni qayerdadir vaqtincha saqlashni talab
    qilardi va "kod keldi, lekin sahifa yopildi" holatida hammasi
    yo'qolardi.
    """
    email = payload.email.lower().strip()

    existing = await db.execute(select(User).where(User.email == email))
    user = existing.scalars().first()

    if user:
        if user.email_verified:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu email allaqachon ro'yxatdan o'tgan. Kiring yoki parolni tiklang.",
            )
        # Tasdiqlanmagan hisob — ma'lumotlarni yangilab, kodni qayta yuboramiz.
        user.full_name = payload.full_name
        user.phone = payload.phone
        user.hashed_password = get_password_hash(payload.password)
        if user.store:
            user.store.name = payload.store_name
        resend_after = await auth_service.issue_otp(db, email, "verify")
        await db.commit()
        return OtpIssued(
            detail="Tasdiqlash kodi emailingizga yuborildi",
            resend_after=resend_after,
        )

    store = Store(
        name=payload.store_name,
        phone=payload.phone,
        # Yangi do'konga sinov muddati beriladi: hamma imkoniyatni
        # ko'rib chiqmasa, nimaga pul to'lashini bilmaydi.
        plan="trial",
        plan_expires_at=date.today() + timedelta(days=settings.TRIAL_DAYS),
        referred_by=(payload.referral_code or "").strip().upper() or None,
        referral_code=generate_referral_code(),
    )
    db.add(store)
    await db.flush()

    owner = User(
        store_id=store.id,
        full_name=payload.full_name,
        email=email,
        phone=payload.phone,
        hashed_password=get_password_hash(payload.password),
        is_owner=True,
        email_verified=False,
        # Egaga ruxsatlar o'qilmaydi, lekin bo'sh JSON qoldirmaymiz —
        # kelajakda egani xodimga aylantirish kerak bo'lsa asos bo'ladi.
        permissions=default_permissions(),
    )
    db.add(owner)

    resend_after = await auth_service.issue_otp(db, email, "verify")
    await db.commit()

    return OtpIssued(
        detail="Tasdiqlash kodi emailingizga yuborildi", resend_after=resend_after
    )


@router.post("/verify-email", response_model=Token)
async def verify_email(
    payload: OtpVerifyRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    meta: dict = Depends(deps.client_meta),
):
    """Emailni tasdiqlab, darhol tizimga kiritadi."""
    otp = await auth_service.verify_otp(db, payload.email, payload.code, "verify")

    result = await db.execute(
        select(User).options(selectinload(User.store)).where(User.email == otp.email)
    )
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi")

    user.email_verified = True
    await auth_service.register_device(
        db,
        user,
        device_uid=meta.get("device_uid"),
        user_agent=meta.get("user_agent"),
        ip=meta.get("ip"),
    )
    access = await auth_service.issue_tokens(
        db, user, response, device_uid=meta.get("device_uid")
    )
    await db.commit()
    return Token(access_token=access)


@router.post("/resend-code", response_model=OtpIssued)
async def resend_code(
    payload: OtpResendRequest,
    db: AsyncSession = Depends(get_db),
):
    """Kodni qayta yuborish."""
    resend_after = await auth_service.issue_otp(db, payload.email, payload.purpose)
    await db.commit()
    return OtpIssued(detail="Kod qayta yuborildi", resend_after=resend_after)


# --- Kirish -------------------------------------------------------------------
@router.post("/login", response_model=Token)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    meta: dict = Depends(deps.client_meta),
):
    """Do'kon egasining email va parol bilan kirishi."""
    email = payload.email.lower().strip()

    result = await db.execute(
        select(User).options(selectinload(User.store)).where(User.email == email)
    )
    user = result.scalars().first()

    # Bir xil xabar: "email topilmadi" va "parol noto'g'ri" ni ajratish
    # ro'yxatdan o'tgan emaillarni tanlab olish imkonini berardi.
    if not user or not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email yoki parol noto'g'ri",
        )
    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email yoki parol noto'g'ri",
        )
    if not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email tasdiqlanmagan. Kod so'rab, tasdiqlang.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Hisob bloklangan"
        )

    await auth_service.register_device(
        db,
        user,
        device_uid=payload.device_uid or meta.get("device_uid"),
        label=payload.device_label,
        user_agent=meta.get("user_agent"),
        ip=meta.get("ip"),
    )
    access = await auth_service.issue_tokens(
        db, user, response, device_uid=payload.device_uid
    )
    await db.commit()
    return Token(access_token=access)


@router.post("/login-key", response_model=Token)
async def login_with_key(
    payload: KeyLoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    meta: dict = Depends(deps.client_meta),
):
    """Xodimning kirish kaliti bilan kirishi."""
    result = await db.execute(
        select(User)
        .options(selectinload(User.store))
        .where(User.access_key == payload.access_key)
    )
    user = result.scalars().first()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Kalit noto'g'ri yoki bekor qilingan",
        )

    await auth_service.register_device(
        db,
        user,
        device_uid=payload.device_uid,
        label=payload.device_label,
        user_agent=meta.get("user_agent"),
        ip=meta.get("ip"),
    )
    access = await auth_service.issue_tokens(
        db, user, response, device_uid=payload.device_uid
    )
    await db.commit()
    return Token(access_token=access)


@router.post("/refresh", response_model=Token)
async def refresh_token(
    response: Response,
    db: AsyncSession = Depends(get_db),
    refresh_cookie: Optional[str] = Cookie(
        default=None, alias=settings.REFRESH_COOKIE_NAME
    ),
):
    """
    Access tokenni yangilaydi.

    Rotation: eski refresh yozuvi o'chib, yangisi yoziladi. O'g'irlangan
    token bir martadan ortiq ishlamaydi.
    """
    if not refresh_cookie:
        raise deps.CREDENTIALS_ERROR

    try:
        payload = decode_token(refresh_cookie)
    except JWTError:
        raise deps.CREDENTIALS_ERROR

    if payload.get("type") != TOKEN_TYPE_REFRESH:
        raise deps.CREDENTIALS_ERROR

    jti = payload.get("jti")
    result = await db.execute(select(RefreshToken).where(RefreshToken.jti == jti))
    stored = result.scalars().first()
    if not stored:
        # Yozuv yo'q — token bekor qilingan (chiqish qilingan yoki
        # allaqachon ishlatilgan).
        raise deps.CREDENTIALS_ERROR

    user_result = await db.execute(
        select(User)
        .options(selectinload(User.store))
        .where(User.id == int(payload["sub"]))
    )
    user = user_result.scalars().first()
    if not user or not user.is_active:
        raise deps.CREDENTIALS_ERROR

    await auth_service.revoke_refresh(db, jti)
    access = await auth_service.issue_tokens(
        db, user, response, device_uid=stored.device_uid
    )
    await db.commit()
    return Token(access_token=access)


@router.post("/logout", response_model=Message)
async def logout(
    response: Response,
    db: AsyncSession = Depends(get_db),
    refresh_cookie: Optional[str] = Cookie(
        default=None, alias=settings.REFRESH_COOKIE_NAME
    ),
):
    """Chiqish: refresh tokenni bekor qiladi va cookie'ni o'chiradi."""
    if refresh_cookie:
        try:
            payload = decode_token(refresh_cookie)
            if payload.get("jti"):
                await auth_service.revoke_refresh(db, payload["jti"])
                await db.commit()
        except JWTError:
            # Yaroqsiz token bilan ham chiqish muvaffaqiyatli hisoblanadi:
            # foydalanuvchining maqsadi — seansni tugatish, va u tugadi.
            pass

    auth_service.clear_refresh_cookie(response)
    return Message(detail="Tizimdan chiqdingiz")


# --- Parolni tiklash ----------------------------------------------------------
@router.post("/password-reset", response_model=OtpIssued)
async def request_password_reset(
    payload: PasswordResetRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Parolni tiklash uchun kod so'rash.

    Email topilmasa ham MUVAFFAQIYATLI javob qaytadi: aks holda bu
    endpoint ro'yxatdan o'tgan emaillarni tekshirish vositasiga
    aylanardi.
    """
    email = payload.email.lower().strip()
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalars().first()

    resend_after = settings.OTP_RESEND_SECONDS
    if user:
        resend_after = await auth_service.issue_otp(db, email, "reset")
        await db.commit()

    return OtpIssued(
        detail="Agar bunday email ro'yxatdan o'tgan bo'lsa, kod yuborildi",
        resend_after=resend_after,
    )


@router.post("/password-reset/verify", response_model=ResetTokenResponse)
async def verify_reset_code(
    payload: OtpVerifyRequest,
    db: AsyncSession = Depends(get_db),
):
    """Kodni tekshirib, parol o'rnatish uchun bir martalik token beradi."""
    otp = await auth_service.verify_otp(db, payload.email, payload.code, "reset")
    token = await auth_service.issue_reset_token(db, otp)
    await db.commit()
    return ResetTokenResponse(reset_token=token)


@router.post("/password-reset/confirm", response_model=Message)
async def confirm_password_reset(
    payload: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
):
    """Yangi parolni o'rnatadi."""
    result = await db.execute(
        select(OtpCode).where(OtpCode.reset_token == payload.reset_token)
    )
    otp = result.scalars().first()
    if not otp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token yaroqsiz. Kodni qayta so'rang.",
        )

    user_result = await db.execute(select(User).where(User.email == otp.email))
    user = user_result.scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi")

    user.hashed_password = get_password_hash(payload.new_password)
    # Parol tiklandi — email ham tasdiqlangan hisoblanadi: kod aynan
    # o'sha pochtaga kelgan.
    user.email_verified = True

    # Barcha seanslarni tugatamiz: parol o'g'irlangan bo'lsa, buzg'unchi
    # ochiq turgan seansda qolib ketmasligi kerak.
    await db.execute(
        RefreshToken.__table__.delete().where(RefreshToken.user_id == user.id)
    )
    # Token bir martalik.
    otp.reset_token = None
    await db.commit()

    return Message(detail="Parol yangilandi. Endi kirishingiz mumkin.")


@router.post("/change-password", response_model=Message)
async def change_password(
    payload: PasswordChangeRequest,
    user: deps.CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """Tizim ichida parol almashtirish (faqat ega uchun — xodimda parol yo'q)."""
    if not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sizda parol yo'q — kalit bilan kirasiz",
        )
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Joriy parol noto'g'ri"
        )

    user.hashed_password = get_password_hash(payload.new_password)
    await db.commit()
    return Message(detail="Parol yangilandi")


# --- Joriy foydalanuvchi ------------------------------------------------------
@router.get("/me", response_model=CurrentUserSchema)
async def read_me(user: deps.CurrentUser):
    """
    Kassa ishga tushganda kerak bo'ladigan hamma narsa bitta so'rovda.

    Ruxsatlar egada BO'SH lug'at bo'lib qaytadi — frontend `is_owner`
    bo'yicha hamma ekranni ochadi, va "egaga qaysi ruxsat berilgan"
    degan savol umuman tug'ilmaydi.
    """
    store_type = get_store_type(user.store.store_type)
    return CurrentUserSchema(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        is_owner=user.is_owner,
        is_superadmin=user.is_superadmin,
        role_title=user.role_title,
        language=user.language,
        theme=user.theme,
        permissions={} if user.is_owner else normalize_permissions(user.permissions),
        store=StoreBrief(
            id=user.store.id,
            name=user.store.name,
            currency=user.store.currency,
            language=user.store.language,
            timezone=user.store.timezone,
            allow_negative_stock=user.store.allow_negative_stock,
            low_stock_threshold=float(user.store.low_stock_threshold),
            plan=user.store.plan,
            plan_expires_at=user.store.plan_expires_at,
            is_premium=user.store.is_premium,
            shop_enabled=user.store.shop_enabled,
            store_type=store_type.code,
            store_type_label=store_type.label_uz,
            parent_id=user.store.parent_id,
            units=[serialize_unit(u) for u in units_for(store_type.code)],
        ),
    )

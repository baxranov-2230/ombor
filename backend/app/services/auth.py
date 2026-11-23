"""Autentifikatsiya yordamchilari: OTP, qurilmalar, tokenlar."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.jwt import create_access_token, create_refresh_token
from app.core.security import generate_otp_code, generate_token
from app.models.user import Device, OtpCode, RefreshToken, User
from app.services import mailer


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --- OTP ----------------------------------------------------------------------
async def issue_otp(db: AsyncSession, email: str, purpose: str) -> int:
    """
    Kod yaratib, emailga yuboradi.

    Qaytaradi: keyingi kod so'rashgacha necha sekund kutish kerak.

    Eski kodlar o'chiriladi: bir vaqtda faqat bitta amaldagi kod
    bo'lishi kerak, aks holda "qaysi kod to'g'ri?" degan chalkashlik
    paydo bo'ladi.
    """
    email = email.lower().strip()

    # Spamdan himoya: oldingi kod hali "yosh" bo'lsa, yangisini bermaymiz.
    recent = await db.execute(
        select(OtpCode)
        .where(OtpCode.email == email, OtpCode.purpose == purpose)
        .order_by(OtpCode.created_at.desc())
        .limit(1)
    )
    last = recent.scalars().first()
    if last:
        age = (_now() - last.created_at).total_seconds()
        if age < settings.OTP_RESEND_SECONDS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Yangi kodni {int(settings.OTP_RESEND_SECONDS - age)} "
                    f"soniyadan keyin so'rang"
                ),
            )

    await db.execute(
        delete(OtpCode).where(OtpCode.email == email, OtpCode.purpose == purpose)
    )

    code = generate_otp_code()
    db.add(
        OtpCode(
            email=email,
            code=code,
            purpose=purpose,
            expires_at=_now() + timedelta(minutes=settings.OTP_TTL_MINUTES),
        )
    )
    await db.flush()

    mailer.send_otp(email, code, purpose)
    return settings.OTP_RESEND_SECONDS


async def verify_otp(
    db: AsyncSession, email: str, code: str, purpose: str
) -> OtpCode:
    """
    Kodni tekshiradi.

    Noto'g'ri urinishlar sanaladi: `OTP_MAX_ATTEMPTS` dan keyin kod
    kuyadi va yangisini so'rash kerak bo'ladi. Bu 6 xonali kodni
    tanlab olishning oldini oladi — usiz million urinish yetarli
    bo'lardi.
    """
    email = email.lower().strip()

    result = await db.execute(
        select(OtpCode)
        .where(OtpCode.email == email, OtpCode.purpose == purpose)
        .order_by(OtpCode.created_at.desc())
        .limit(1)
    )
    otp = result.scalars().first()

    if not otp or otp.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Kod topilmadi. Yangi kod so'rang.",
        )
    if otp.expires_at < _now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Kod muddati tugagan. Yangi kod so'rang.",
        )
    if otp.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Urinishlar soni tugadi. Yangi kod so'rang.",
        )

    if otp.code != code.strip():
        otp.attempts += 1
        await db.flush()
        left = settings.OTP_MAX_ATTEMPTS - otp.attempts
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Kod noto'g'ri. Yana {left} ta urinish qoldi.",
        )

    otp.used_at = _now()
    await db.flush()
    return otp


async def issue_reset_token(db: AsyncSession, otp: OtpCode) -> str:
    """
    Kod tasdiqlangach beriladigan token.

    Yangi parol aynan shu token bilan o'rnatiladi — kodning o'zini
    ikkinchi marta yubormaslik uchun. Token bir martalik: parol
    o'rnatilgach yozuv o'chadi.
    """
    token = generate_token()
    otp.reset_token = token
    await db.flush()
    return token


# --- Qurilmalar ---------------------------------------------------------------
async def register_device(
    db: AsyncSession,
    user: User,
    *,
    device_uid: Optional[str],
    label: Optional[str] = None,
    user_agent: Optional[str] = None,
    ip: Optional[str] = None,
) -> Optional[Device]:
    """
    Qurilmani ro'yxatga oladi yoki "oxirgi ko'rilgan" vaqtini yangilaydi.

    Chegara (`device_limit`) faqat YANGI qurilmaga tegishli: allaqachon
    ro'yxatdagi qurilmadan qayta kirish har doim mumkin. Aks holda
    chegara 1 bo'lgan xodim brauzerni yopib-ochgach kira olmay qolardi.
    """
    if not device_uid:
        return None

    result = await db.execute(
        select(Device).where(
            Device.user_id == user.id, Device.device_uid == device_uid
        )
    )
    device = result.scalars().first()

    if device:
        device.last_seen_at = _now()
        device.last_ip = ip
        if user_agent:
            device.user_agent = user_agent[:400]
        await db.flush()
        return device

    # Yangi qurilma — chegarani tekshiramiz. Ega uchun cheklov yo'q:
    # u telefonidan ham, kompyuteridan ham kira olishi kerak.
    if not user.is_owner:
        count_result = await db.execute(
            select(func.count()).select_from(Device).where(Device.user_id == user.id)
        )
        if int(count_result.scalar_one()) >= user.device_limit:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Bu kalit boshqa qurilmaga biriktirilgan. "
                    "Do'kon egasi «Xodimlar» bo'limida eski qurilmani o'chirsin."
                ),
            )

    device = Device(
        user_id=user.id,
        device_uid=device_uid,
        label=label,
        user_agent=(user_agent or "")[:400] or None,
        last_ip=ip,
        last_seen_at=_now(),
    )
    db.add(device)
    await db.flush()
    return device


# --- Tokenlar -----------------------------------------------------------------
async def issue_tokens(
    db: AsyncSession,
    user: User,
    response: Response,
    *,
    device_uid: Optional[str] = None,
) -> str:
    """
    Access token qaytaradi, refresh tokenni cookie'ga yozadi.

    Refresh token javob TANASIDA qaytmaydi: httpOnly cookie'ni
    JavaScript o'qiy olmaydi, demak XSS orqali o'g'irlab bo'lmaydi.
    """
    jti = generate_token(16)
    expires = _now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    db.add(
        RefreshToken(
            user_id=user.id, jti=jti, expires_at=expires, device_uid=device_uid
        )
    )

    refresh = create_refresh_token(user.id, jti=jti)
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path=settings.COOKIE_PATH,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600,
    )

    user.last_login_at = _now()
    await db.flush()

    return create_access_token(
        user.id, store_id=user.store_id, is_owner=user.is_owner
    )


async def revoke_refresh(db: AsyncSession, jti: str) -> None:
    await db.execute(delete(RefreshToken).where(RefreshToken.jti == jti))


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path=settings.COOKIE_PATH,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )

"""JWT tokenlarni yaratish va o'qish."""

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from jose import jwt

from app.core.config import settings

ALGORITHM = "HS256"

# Token turi payload'da `type` maydonida saqlanadi. Refresh tokenni
# access token o'rniga ishlatib bo'lmasligi uchun kerak: ikkalasi ham
# bir xil kalit bilan imzolanadi, farqi faqat shu maydonda.
TOKEN_TYPE_ACCESS = "access"
TOKEN_TYPE_REFRESH = "refresh"


def create_access_token(
    subject: str | int,
    *,
    store_id: int,
    is_owner: bool,
    expires_delta: Optional[timedelta] = None,
    extra: Optional[dict[str, Any]] = None,
) -> str:
    """
    Access token.

    `store_id` payload ichida yuriydi — deyarli har bir so'rov do'kon
    bo'yicha filtrlanadi, va uni har safar bazadan qayta o'qish ortiqcha
    so'rov bo'lardi. Xodim boshqa do'konga o'tolmaydi: token qayta
    beriladi, ichidagi do'kon o'zgarmaydi.
    """
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload: dict[str, Any] = {
        "sub": str(subject),
        "store_id": store_id,
        "is_owner": is_owner,
        "type": TOKEN_TYPE_ACCESS,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(
    subject: str | int,
    *,
    jti: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Refresh token.

    `jti` — bazadagi RefreshToken yozuvining identifikatori. Shu tufayli
    tokenni bekor qilish mumkin: chiqishda yozuv o'chiriladi va eski
    token endi ishlamaydi (JWT'ning o'zi "bekor qilib bo'lmaydigan"
    bo'lgani uchun bunday ro'yxat kerak).
    """
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    payload = {
        "sub": str(subject),
        "jti": jti,
        "type": TOKEN_TYPE_REFRESH,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    """Tokenni ochadi. Yaroqsiz bo'lsa `jose.JWTError` ko'taradi."""
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])

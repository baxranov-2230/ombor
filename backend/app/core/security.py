"""Parol va kalitlar bilan ishlash."""

import secrets
import string

from passlib.context import CryptContext

# argon2 — parol hash uchun bugungi tavsiya. bcrypt'dan farqli o'laroq
# parol uzunligiga cheklov qo'ymaydi va GPU bilan tanlashga chidamliroq.
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


# --- Xodim kirish kaliti ------------------------------------------------------
# Format: OX-XXXX-XXXX-XXXX-XXXX. Xodim emailsiz, faqat shu kalit bilan
# kiradi — do'kon egasi uni "Xodimlar" bo'limida chiqarib beradi.
#
# Alifboda chalkashadigan belgilar YO'Q: 0/O, 1/I/L. Kalit qog'ozga yozib
# beriladi va og'zaki aytiladi, shuning uchun "nol edimi yoki O edimi"
# degan savol umuman tug'ilmasligi kerak.
KEY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
KEY_PREFIX = "OX"
KEY_GROUPS = 4  # nechta guruh
KEY_GROUP_LEN = 4  # har guruhda nechta belgi


def generate_access_key() -> str:
    """Yangi xodim kaliti: OX-A3KM-92PQ-XT4R-7WHN."""
    groups = [
        "".join(secrets.choice(KEY_ALPHABET) for _ in range(KEY_GROUP_LEN))
        for _ in range(KEY_GROUPS)
    ]
    return "-".join([KEY_PREFIX, *groups])


def normalize_access_key(raw: str) -> str:
    """
    Foydalanuvchi kiritgan kalitni bazadagi ko'rinishga keltiradi.

    Odam kalitni chiziqchasiz, kichik harflarda yoki ortiqcha bo'shliq
    bilan kiritishi mumkin — bularning hammasi bir xil kalit hisoblanadi.
    """
    cleaned = "".join(ch for ch in (raw or "").upper() if ch.isalnum())
    if not cleaned.startswith(KEY_PREFIX):
        return cleaned
    body = cleaned[len(KEY_PREFIX):]
    groups = [
        body[i:i + KEY_GROUP_LEN] for i in range(0, len(body), KEY_GROUP_LEN)
    ]
    return "-".join([KEY_PREFIX, *groups])


def generate_otp_code(length: int = 6) -> str:
    """Emailga yuboriladigan raqamli kod."""
    return "".join(secrets.choice(string.digits) for _ in range(length))


def generate_token(nbytes: int = 32) -> str:
    """Refresh token / bir martalik havola uchun tasodifiy satr."""
    return secrets.token_urlsafe(nbytes)


def generate_referral_code(length: int = 6) -> str:
    """Hamkor kodi — ro'yxatdan o'tishda kiritiladi."""
    return "".join(secrets.choice(KEY_ALPHABET) for _ in range(length))

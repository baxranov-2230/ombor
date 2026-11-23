"""
Email yuborish.

SMTP sozlanmagan bo'lsa xat YUBORILMAYDI, kod logga yoziladi. Bu
ataylab: lokal ishlab chiqishda pochta serveri sozlash shart emas —
`docker compose logs backend` da kodni ko'rib, ro'yxatdan o'tishni
davom ettirish mumkin.
"""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def _send(to: str, subject: str, body: str) -> None:
    if not settings.SMTP_HOST:
        # Sozlanmagan — faqat log. Xato ko'tarmaymiz: ro'yxatdan o'tish
        # pochta serveri yo'qligi sababli to'xtab qolmasligi kerak.
        logger.warning(
            "SMTP sozlanmagan. %s uchun xat: %s\n%s", to, subject, body
        )
        return

    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            if settings.SMTP_TLS:
                smtp.starttls()
            if settings.SMTP_USER:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(message)
    except Exception:
        # Xat ketmagani — ro'yxatdan o'tishni bekor qilish uchun asos
        # emas: foydalanuvchi kodni qayta so'ray oladi. Sabab logda
        # qoladi.
        logger.exception("Xat yuborilmadi: %s", to)


def send_otp(to: str, code: str, purpose: str) -> None:
    """Tasdiqlash yoki parol tiklash kodi."""
    if purpose == "reset":
        subject = "Ombor POS — parolni tiklash"
        intro = "Parolni tiklash uchun kod:"
    else:
        subject = "Ombor POS — emailni tasdiqlash"
        intro = "Ro'yxatdan o'tishni yakunlash uchun kod:"

    body = (
        f"{intro}\n\n"
        f"    {code}\n\n"
        f"Kod {settings.OTP_TTL_MINUTES} daqiqa amal qiladi.\n"
        f"Agar bu so'rovni siz yubormagan bo'lsangiz, xatni e'tiborsiz qoldiring.\n"
    )
    _send(to, subject, body)


def send_worker_key(to: str, full_name: str, access_key: str, store_name: str) -> None:
    """Xodimga kirish kaliti (ega uni pochta orqali yubormoqchi bo'lsa)."""
    body = (
        f"Assalomu alaykum, {full_name}!\n\n"
        f"«{store_name}» do'koni kassasiga kirish kalitingiz:\n\n"
        f"    {access_key}\n\n"
        f"Kalitni hech kimga bermang.\n"
    )
    _send(to, "Ombor POS — kirish kaliti", body)

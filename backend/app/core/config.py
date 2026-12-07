from typing import Annotated, List, Union

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, NoDecode


class Settings(BaseSettings):
    PROJECT_NAME: str = "Ombor POS"
    API_V1_STR: str = "/api/v1"
    BASE_URL: str = "http://localhost/rest/api/v1"

    # Kassa versiyasi. Frontend har so'rovda `X-App-Version` sarlavhasida
    # o'z versiyasini yuboradi; MIN_APP_VERSION dan past bo'lsa, majburiy
    # yangilash ekrani ko'rsatiladi. Bitta manba — ikkita raqam bo'lib
    # ketmasligi uchun (eski OmborX'da aynan shu muammo bo'lgan).
    APP_VERSION: int = 1
    MIN_APP_VERSION: int = 1

    # CORS.
    #
    # `NoDecode` — .env dagi qiymat vergul bilan ajratilgan oddiy satr
    # ("http://a,http://b"). Usiz pydantic-settings ro'yxat turini
    # ko'rib, qiymatni validatorgacha JSON deb o'qishga urinadi va
    # butun sozlamalar yuklanmay qoladi. NoDecode xom satrni pastdagi
    # validatorga o'tkazib beradi.
    BACKEND_CORS_ORIGINS: Annotated[List[AnyHttpUrl], NoDecode] = []

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> Union[List[str], str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    # --- Ma'lumotlar bazasi ---
    DATABASE_URL: str
    # SQL so'rovlarini logga yozish. Productionda False bo'lishi kerak —
    # aks holda har bir so'rov parametrlari bilan logga tushib, javob
    # vaqtini sezilarli oshiradi.
    SQL_ECHO: bool = False

    # --- Xavfsizlik ---
    SECRET_KEY: str
    # Kassa smena davomida ochiq turadi, shuning uchun access token
    # boshqa loyihalardagidan uzunroq: kassir har 15 daqiqada uzilib
    # qolmasligi kerak. Xavfsizlik refresh token va qurilmaga bog'langan
    # kalit hisobiga saqlanadi.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # Refresh token httpOnly cookie sozlamalari
    REFRESH_COOKIE_NAME: str = "ombor_refresh"
    # Production (https) da True bo'lishi shart. Lokal dev (http) uchun
    # .env da False qiling.
    COOKIE_SECURE: bool = False
    # Cross-site bo'lsa "none" (COOKIE_SECURE=True bilan), aks holda "lax"
    COOKIE_SAMESITE: str = "lax"
    # Cookie qaysi path uchun yuboriladi (refresh/logout endpointlari)
    COOKIE_PATH: str = "/rest/api/v1/auth"

    # --- Ro'yxatdan o'tish va parol tiklash (OTP) ---
    # Emailga yuboriladigan 6 xonali kod necha daqiqa amal qiladi.
    OTP_TTL_MINUTES: int = 15
    # Bitta kodga necha marta noto'g'ri urinish mumkin — keyin kod kuyadi.
    OTP_MAX_ATTEMPTS: int = 5
    # Yangi kod so'rash oralig'i (sekund) — spamdan himoya.
    OTP_RESEND_SECONDS: int = 60

    # --- SMTP (tasdiqlash xatlari) ---
    # Bo'sh bo'lsa xat yuborilmaydi, kod faqat logga yoziladi. Lokal
    # ishlashda aynan shu rejim qulay: pochta sozlamasdan ro'yxatdan
    # o'tish mumkin.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "Ombor POS <noreply@ombor.local>"
    SMTP_TLS: bool = True

    # --- Fayllar ---
    # Nisbiy yo'l — ishchi katalogga nisbatan. Konteynerda WORKDIR=/app,
    # ya'ni /app/uploads; lokal ishga tushirishda backend/uploads.
    UPLOAD_DIR: str = "uploads"
    # Tovar rasmi shu o'lchamgacha kichraytiriladi (px, uzun tomoni).
    # Katalogda 4 MB original rasm kerak emas — kassa uni grid'da 200px
    # qilib ko'rsatadi.
    IMAGE_MAX_SIDE: int = 1024

    # --- Biznes qoidalari ---
    # Bepul rejada nechta xodim va tovar mumkin. Premium'ga o'tishni
    # taklif qilish shu chegaralarga tayanadi.
    FREE_PLAN_MAX_WORKERS: int = 2
    FREE_PLAN_MAX_PRODUCTS: int = 300
    # Sinov muddati (kun) — yangi do'kon ro'yxatdan o'tganda beriladi.
    TRIAL_DAYS: int = 14
    # Premium tarifning bir oylik narxi (so'm). Admin to'lov belgilaganda
    # summa shu bo'yicha taklif qilinadi, lekin qo'lda o'zgartirsa bo'ladi.
    PREMIUM_MONTHLY_PRICE: int = 150000

    class Config:
        case_sensitive = True
        env_file = ".env"
        extra = "ignore"


settings = Settings()

import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api.v1.api import api_router
from app.core.config import settings

# Modellarni ro'yxatdan o'tkazish uchun — usiz relationship'lar
# bir-birini topa olmaydi.
from app.db import base  # noqa: F401

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    # Nginx `/rest/` ni backendga uzatadi; FastAPI shu prefiksni bilishi
    # kerak, aks holda Swagger va redirect'lar noto'g'ri manzil beradi.
    root_path="/rest",
)

# httpOnly cookie (refresh token) ishlashi uchun allow_credentials=True bilan
# birga aniq origin ro'yxati kerak — "*" wildcard credentials bilan ishlamaydi.
cors_origins = [str(o).rstrip("/") for o in settings.BACKEND_CORS_ORIGINS]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins or ["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Frontend versiyani sarlavhada yuboradi va javobdagi sarlavhalarni
    # o'qishi kerak bo'lishi mumkin.
    expose_headers=["X-App-Version"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)

# Yuklangan fayllar (tovar rasmlari, bannerlar). Nginx ham shu manzilni
# proksilaydi — productionda statikani u beradi, bu yerdagi mount esa
# nginxsiz ishga tushirishni (lokal dev) ta'minlaydi.
_upload_dir = Path(settings.UPLOAD_DIR)
_upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(_upload_dir)), name="uploads")


# --- Xatolarni tushunarli javobga aylantirish --------------------------------
# Hech bir amal "jim" qolmasligi kerak: ushlanmagan baza xatosi ham
# foydalanuvchi o'qiy oladigan sabab bo'lib qaytadi, quruq 500 emas.


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    """Bog'liqlik xatosi (FK / NOT NULL / UNIQUE) — 409 va aniq sabab."""
    logger.warning("IntegrityError on %s %s: %s", request.method, request.url.path, exc)

    text = str(getattr(exc, "orig", exc)).lower()
    if "unique" in text or "duplicate" in text:
        detail = "Bunday yozuv allaqachon mavjud."
    elif "foreign key" in text:
        detail = (
            "Bu yozuvga boshqa ma'lumotlar bog'langan — avval ularni o'chiring."
        )
    elif "not null" in text:
        detail = "Majburiy maydon to'ldirilmagan."
    else:
        detail = "Ma'lumotlar butunligi buzildi va amal bajarilmadi."

    return JSONResponse(status_code=409, content={"detail": detail})


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
    """Boshqa baza xatolari — sabab logda, foydalanuvchiga tushunarli matn."""
    logger.exception("Database error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": (
                "Ma'lumotlar bazasida xatolik yuz berdi va amal bajarilmadi. "
                "Qaytadan urinib ko'ring; takrorlansa administratorga murojaat qiling."
            )
        },
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    """Kutilmagan xato — hech bo'lmasa nima bo'lganini aytadi."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": (
                f"Amal bajarilmadi (kutilmagan xatolik: {type(exc).__name__}). "
                "Administratorga murojaat qiling."
            )
        },
    )


@app.get("/health", tags=["service"])
def health_check():
    return {
        "status": "ok",
        "app": settings.PROJECT_NAME,
        "version": settings.APP_VERSION,
    }


@app.get("/", tags=["service"])
def root():
    return {"message": "Ombor POS API", "docs": "/rest/docs"}

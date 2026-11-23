from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# `echo` — har bir SQL so'rovni parametrlari bilan logga yozadi. Bu
# tuzatish (debug) uchun foydali, lekin productionda jiddiy sekinlashtiradi.
# Kerak bo'lsa `.env` da SQL_ECHO=True.
#
# `pool_pre_ping` — uzilib qolgan ulanishlarni avtomatik tiklaydi. Kassa
# tunda ishlamay turadi, ertalab esa birinchi so'rov "eski" ulanishga
# tushishi mumkin; pre_ping bo'lmasa u xato bilan qaytardi.
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.SQL_ECHO,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_recycle=1800,
)

SessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)

# Fon vazifalari uchun alias.
async_session_maker = SessionLocal


async def get_db():
    async with SessionLocal() as session:
        yield session

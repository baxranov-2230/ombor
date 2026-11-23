from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column


class Base(DeclarativeBase):
    id: Any
    __name__: str

    @declared_attr.directive
    def __tablename__(cls) -> str:
        return cls.__name__.lower()


class TimestampMixin:
    """
    `created_at` / `updated_at` — deyarli har bir jadvalda kerak.

    Vaqt serverda (`func.now()`) qo'yiladi, Python'da emas: kassa
    telefonining soati noto'g'ri bo'lishi mumkin, va hisobotlar aynan shu
    ustunlar bo'yicha guruhlanadi. Timezone bilan saqlanadi — do'konlar
    turli vaqt mintaqalarida bo'lishi mumkin.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

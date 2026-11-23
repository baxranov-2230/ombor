"""Umumiy sxemalar: sahifalash, oddiy javoblar."""

from datetime import date
from typing import Generic, Optional, Sequence, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """
    Sahifalangan ro'yxat.

    `total` har doim qaytariladi — frontendda "1234 ta tovar" yozuvi va
    sahifalar soni aynan shundan chiqadi. Bu qo'shimcha COUNT so'rovi
    demak, lekin usiz ro'yxat oxirigacha "yana bormi?" degan savol
    javobsiz qolardi.
    """

    items: Sequence[T]
    total: int
    page: int
    size: int

    @property
    def pages(self) -> int:
        return (self.total + self.size - 1) // self.size if self.size else 0


class PageParams(BaseModel):
    page: int = Field(default=1, ge=1)
    size: int = Field(default=50, ge=1, le=500)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


class DateRange(BaseModel):
    """
    Hisobot davri.

    Ikkala chekka ham INKLYUZIV: `date_to` kuni ham hisobga kiradi.
    Foydalanuvchi "1-dan 31-gacha" deganda 31-kunni ham nazarda tutadi,
    va SQL'dagi `< date_to` odatiy xatolik manbai.
    """

    date_from: Optional[date] = None
    date_to: Optional[date] = None


class Message(BaseModel):
    """Oddiy javob: `{"detail": "..."}`."""

    detail: str


class IdResponse(BaseModel):
    id: int


class BulkResult(BaseModel):
    """Ommaviy amal natijasi (import, ommaviy o'chirish)."""

    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[str] = Field(default_factory=list)

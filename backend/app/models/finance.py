"""Xarajatlar — savdodan tashqari pul chiqimi."""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User


class ExpenseCategory(Base, TimestampMixin):
    """
    Xarajat turkumi: ijara, ish haqi, transport, kommunal.

    Erkin matn emas, alohida jadval: oy oxirida "nimaga qancha ketdi"
    degan savolga javob turkumlar bo'yicha guruhlashdan chiqadi, va
    "Ijara"/"ijara"/"IJARA" uchta alohida qator bo'lib ko'rinmasligi kerak.
    """

    __tablename__ = "expense_categories"
    __table_args__ = (
        UniqueConstraint("store_id", "name", name="uq_expcat_store_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    color: Mapped[Optional[str]] = mapped_column(String(16))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Expense(Base, TimestampMixin):
    """
    Xarajat.

    `spent_on` — xarajat SANASI, `created_at` esa yozuv qachon
    kiritilgani. Ikkalasi kerak: kechagi taksini bugun kiritish odatiy
    hol, lekin hisobotda u kechagi kunga tushishi kerak.
    """

    __tablename__ = "expenses"
    __table_args__ = (Index("ix_expense_store_date", "store_id", "spent_on"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("expense_categories.id", ondelete="SET NULL"), index=True
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    spent_on: Mapped[date] = mapped_column(Date, nullable=False)
    payment_type: Mapped[str] = mapped_column(
        String(16), default="cash", nullable=False
    )
    note: Mapped[Optional[str]] = mapped_column(Text)

    category: Mapped[Optional["ExpenseCategory"]] = relationship(
        "ExpenseCategory", lazy="joined"
    )
    created_by: Mapped[Optional["User"]] = relationship("User", lazy="joined")

"""Statistika va bosh ekran jamlanmasi."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import deps
from app.db.session import get_db
from app.schemas.stats import DashboardResponse, StatsResponse
from app.services import stats as stats_service

router = APIRouter()


@router.get("", response_model=StatsResponse)
async def get_stats(
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
    _: object = Depends(deps.require("can_view_statistics")),
    date_from: date | None = None,
    date_to: date | None = None,
    group_by: str = Query(default="day", pattern="^(day|hour)$"),
):
    """
    Statistika ekranining butun mazmuni — bitta so'rovda.

    Davr ko'rsatilmasa: oxirgi 30 kun. Bir kunlik davr uchun soatlik
    guruhlash mantiqiyroq, shuning uchun `group_by=hour` ni frontend
    o'zi tanlaydi.
    """
    if date_to is None:
        date_to = date.today()
    if date_from is None:
        date_from = date_to - timedelta(days=29)

    return await stats_service.build_stats(
        db,
        store_id=store.id,
        date_from=date_from,
        date_to=date_to,
        show_profit=deps.can_see_profit(user),
        group_by=group_by,
    )


@router.get("/dashboard", response_model=DashboardResponse)
async def get_dashboard(
    user: deps.CurrentUser,
    store: deps.CurrentStore,
    db: AsyncSession = Depends(get_db),
):
    """
    Bosh ekrandagi kartochkalar.

    Alohida ruxsat talab qilmaydi: kassir ham bugungi tushumini va
    tugayotgan tovarlarni ko'rishi kerak. Foyda esa `can_view_profit`
    ruxsatisiz NULL bo'lib keladi.
    """
    return await stats_service.build_dashboard(
        db,
        store_id=store.id,
        show_profit=deps.can_see_profit(user),
        low_threshold=store.low_stock_threshold,
    )

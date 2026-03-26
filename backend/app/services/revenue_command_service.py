"""Single pane snapshot for revenue operations (command center)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.avatar import Funnel
from app.models.offer import Offer
from app.models.product_engine import Product
from app.services.feature_flags import get_all_flags
from app.services.ltv_engine import get_ltv_summary
from app.services.owned_distribution_service import aggregate_email_metrics


async def _scalar_int(session: AsyncSession, stmt) -> int:
    try:
        return int((await session.scalar(stmt)) or 0)
    except ProgrammingError:
        return 0


async def get_revenue_overview(session: AsyncSession) -> dict:
    products = await _scalar_int(session, select(func.count(Product.id)))
    funnels = await _scalar_int(session, select(func.count(Funnel.id)))
    offers = await _scalar_int(session, select(func.count(Offer.id)))
    try:
        email_block = await aggregate_email_metrics(session)
    except ProgrammingError:
        email_block = {"note": "owned_distribution_tables_unavailable"}
    try:
        ltv = await get_ltv_summary(session)
    except Exception:
        ltv = {"note": "ltv_summary_unavailable"}
    flags = await get_all_flags(session)
    enabled = sum(1 for f in flags if f.get("enabled"))
    return {
        "inventory": {
            "products": products,
            "funnels": funnels,
            "offers": offers,
        },
        "owned_distribution": email_block,
        "ltv": ltv,
        "feature_flags": {
            "enabled_count": enabled,
            "total": len(flags),
            "all_on": enabled >= len(flags) and len(flags) > 0,
        },
    }

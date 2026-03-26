"""Per-user lifetime value metrics, retention curve, and conversion timing."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.unified_identity import UnifiedUser, UserRevenue


async def compute_ltv_metrics(session: AsyncSession, unified_user_id: uuid.UUID) -> dict[str, Any]:
    u = await session.get(UnifiedUser, unified_user_id)
    if not u:
        raise ValueError("unified_user_not_found")

    by_offer_type = (
        await session.execute(
            select(UserRevenue.offer_type, func.coalesce(func.sum(UserRevenue.amount), 0))
            .where(
                UserRevenue.unified_user_id == unified_user_id,
                UserRevenue.revenue_kind != "refund",
            )
            .group_by(UserRevenue.offer_type)
        )
    ).all()

    revenue_by_offer_type: dict[str, Decimal] = {}
    for ot, amt in by_offer_type:
        key = ot or "unknown"
        revenue_by_offer_type[key] = Decimal(amt or 0)

    by_niche = (
        await session.execute(
            select(UserRevenue.niche_id, func.coalesce(func.sum(UserRevenue.amount), 0))
            .where(
                UserRevenue.unified_user_id == unified_user_id,
                UserRevenue.revenue_kind != "refund",
            )
            .group_by(UserRevenue.niche_id)
        )
    ).all()

    revenue_by_niche: dict[str, Decimal] = {}
    for nid, amt in by_niche:
        key = str(nid) if nid else "unknown"
        revenue_by_niche[key] = Decimal(amt or 0)

    ttf: float | None = None
    if u.first_conversion_at and u.first_seen_at:
        ttf = (u.first_conversion_at - u.first_seen_at).total_seconds()

    retention_curve = await _retention_curve(session, unified_user_id)

    return {
        "unified_user_id": unified_user_id,
        "total_revenue": u.total_revenue,
        "order_count": u.order_count,
        "avg_order_value": u.avg_order_value,
        "revenue_by_offer_type": revenue_by_offer_type,
        "revenue_by_niche": revenue_by_niche,
        "time_to_first_conversion_seconds": ttf,
        "retention_curve": retention_curve,
    }


async def _retention_curve(session: AsyncSession, unified_user_id: uuid.UUID) -> list[dict[str, Any]]:
    """Simple cumulative revenue by day since first conversion (or first revenue)."""
    rows = (
        await session.execute(
            select(UserRevenue.recorded_at, UserRevenue.amount, UserRevenue.revenue_kind)
            .where(UserRevenue.unified_user_id == unified_user_id)
            .order_by(UserRevenue.recorded_at.asc())
        )
    ).all()

    if not rows:
        return []

    anchor = rows[0][0]
    if not isinstance(anchor, datetime):
        return []

    cumulative = Decimal(0)
    curve: list[dict[str, Any]] = []
    for recorded_at, amount, kind in rows:
        if kind == "refund":
            cumulative -= abs(Decimal(amount or 0))
        else:
            cumulative += Decimal(amount or 0)
        days = (recorded_at - anchor).total_seconds() / 86400.0
        curve.append(
            {
                "days_since_anchor": round(days, 4),
                "cumulative_revenue": float(cumulative),
                "recorded_at": recorded_at.isoformat(),
            }
        )
    return curve


async def attach_revenue_event_to_user(
    session: AsyncSession,
    *,
    revenue_event_id: uuid.UUID,
    unified_user_id: uuid.UUID,
) -> None:
    from app.models.revenue_event import RevenueEvent
    from app.services.unified_identity_service import record_user_revenue

    existing_ur = (
        await session.execute(
            select(UserRevenue).where(UserRevenue.revenue_event_id == revenue_event_id)
        )
    ).scalar_one_or_none()
    if existing_ur:
        return

    rev = await session.get(RevenueEvent, revenue_event_id)
    if not rev:
        raise ValueError("revenue_event_not_found")
    rev.unified_user_id = unified_user_id

    offer_type = None
    niche_id = None
    if rev.offer_id:
        from app.models.offer import Offer

        offer = await session.get(Offer, rev.offer_id)
        if offer:
            offer_type = offer.offer_type
            niche_id = offer.niche_id

    await record_user_revenue(
        session,
        unified_user_id=unified_user_id,
        amount=Decimal(rev.amount),
        currency=rev.currency,
        revenue_kind="purchase",
        offer_id=rev.offer_id,
        niche_id=niche_id,
        offer_type=offer_type,
        revenue_event_id=revenue_event_id,
        extra_data=None,
        recorded_at=rev.recorded_at,
    )

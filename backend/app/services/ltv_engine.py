"""High-Ticket / LTV Offer System service.

Offer tier management, subscription tracking, backend offer chains,
LTV calculations, and cohort analysis.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ltv_offer import (
    BackendOfferChain, HighTicketOffer, LTVCohort, OfferTier, SubscriptionTracker,
)

logger = structlog.get_logger()


# ── Offer Tiers ──────────────────────────────────────────────────────

DEFAULT_TIERS = [
    {"tier_name": "Low Ticket", "tier_level": 1, "min_payout": 0, "max_payout": 50, "description": "$0–$50 affiliate CPA offers", "strategy_notes": "Volume play — high conversion, low barrier. Use for cold traffic and list building."},
    {"tier_name": "Mid Ticket", "tier_level": 2, "min_payout": 50, "max_payout": 150, "description": "$50–$150 affiliate CPA offers", "strategy_notes": "Balance volume + value. Best for warm traffic and email sequences."},
    {"tier_name": "High Ticket", "tier_level": 3, "min_payout": 150, "max_payout": 500, "description": "$150–$500 affiliate CPA offers", "strategy_notes": "Requires trust. Use avatar content, long-form, and retargeting."},
    {"tier_name": "Premium", "tier_level": 4, "min_payout": 500, "max_payout": None, "description": "$500+ high-ticket or recurring offers", "strategy_notes": "Webinar funnels, phone close, or high-trust avatar sequences."},
    {"tier_name": "Recurring", "tier_level": 5, "min_payout": 10, "max_payout": None, "description": "Subscription/recurring offers at any price", "strategy_notes": "LTV play — acquire at loss if needed, profit on retention."},
]


async def seed_offer_tiers(session: AsyncSession) -> int:
    created = 0
    for tier_data in DEFAULT_TIERS:
        existing = (await session.execute(
            select(OfferTier).where(OfferTier.tier_name == tier_data["tier_name"])
        )).scalar_one_or_none()
        if not existing:
            session.add(OfferTier(id=uuid.uuid4(), **tier_data))
            created += 1
    await session.commit()
    return created


async def list_offer_tiers(session: AsyncSession) -> list[OfferTier]:
    result = await session.execute(select(OfferTier).order_by(OfferTier.tier_level))
    return list(result.scalars().all())


async def classify_offer_tier(session: AsyncSession, payout: float, is_recurring: bool = False) -> OfferTier:
    """Auto-classify an offer into the appropriate tier based on payout."""
    if is_recurring:
        result = await session.execute(select(OfferTier).where(OfferTier.tier_name == "Recurring"))
        tier = result.scalar_one_or_none()
        if tier:
            return tier

    result = await session.execute(
        select(OfferTier).where(
            OfferTier.min_payout <= payout,
        ).order_by(desc(OfferTier.tier_level))
    )
    tiers = list(result.scalars().all())
    for tier in tiers:
        if tier.max_payout is None or payout <= tier.max_payout:
            return tier
    return tiers[-1] if tiers else None


# ── High-Ticket Offer Management ─────────────────────────────────────

async def create_high_ticket_offer(session: AsyncSession, **kwargs) -> HighTicketOffer:
    offer = HighTicketOffer(id=uuid.uuid4(), **kwargs)

    if offer.is_recurring and offer.recurring_amount > 0 and offer.avg_retention_months > 0:
        offer.estimated_ltv = (
            offer.payout_amount +
            (offer.recurring_amount * offer.avg_retention_months)
        )
    else:
        offer.estimated_ltv = offer.payout_amount

    if offer.has_backend_offer and offer.upsell_rate > 0:
        backend_ht = (await session.execute(
            select(HighTicketOffer).where(HighTicketOffer.offer_id == offer.backend_offer_id)
        )).scalar_one_or_none()
        if backend_ht:
            offer.estimated_ltv += backend_ht.payout_amount * offer.upsell_rate

    session.add(offer)
    await session.commit()
    await session.refresh(offer)
    return offer


async def list_high_ticket_offers(
    session: AsyncSession, niche: Optional[str] = None, min_ltv: float = 0,
) -> list[HighTicketOffer]:
    stmt = select(HighTicketOffer).where(HighTicketOffer.estimated_ltv >= min_ltv)
    if niche:
        stmt = stmt.where(HighTicketOffer.niche == niche)
    stmt = stmt.order_by(desc(HighTicketOffer.estimated_ltv))
    result = await session.execute(stmt)
    return list(result.scalars().all())


# ── Backend Offer Chains ─────────────────────────────────────────────

async def create_offer_chain(session: AsyncSession, **kwargs) -> BackendOfferChain:
    chain = BackendOfferChain(id=uuid.uuid4(), **kwargs)
    chain.total_chain_value = (
        chain.frontend_payout +
        (chain.upsell_payout * chain.upsell_conversion_rate) +
        (chain.backend_payout * chain.backend_conversion_rate)
    )
    session.add(chain)
    await session.commit()
    await session.refresh(chain)
    return chain


async def list_offer_chains(session: AsyncSession, niche: Optional[str] = None) -> list[BackendOfferChain]:
    stmt = select(BackendOfferChain).where(BackendOfferChain.is_active == True)
    if niche:
        stmt = stmt.where(BackendOfferChain.niche == niche)
    stmt = stmt.order_by(desc(BackendOfferChain.total_chain_value))
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def best_chain_for_niche(session: AsyncSession, niche: str) -> BackendOfferChain:
    stmt = (
        select(BackendOfferChain)
        .where(BackendOfferChain.is_active == True, BackendOfferChain.niche == niche)
        .order_by(desc(BackendOfferChain.total_chain_value))
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


# ── Subscription Tracking ────────────────────────────────────────────

async def record_subscription_event(
    session: AsyncSession,
    offer_id: uuid.UUID,
    subscriber_ref: str,
    event_type: str,
    amount: float = 0,
    **kwargs,
) -> SubscriptionTracker:
    existing = (await session.execute(
        select(SubscriptionTracker).where(
            SubscriptionTracker.offer_id == offer_id,
            SubscriptionTracker.subscriber_ref == subscriber_ref,
        )
    )).scalar_one_or_none()

    if event_type == "new" or not existing:
        tracker = SubscriptionTracker(
            id=uuid.uuid4(),
            offer_id=offer_id,
            subscriber_ref=subscriber_ref,
            status="active",
            started_at=datetime.now(timezone.utc),
            payments_count=1,
            total_paid=amount,
            monthly_amount=amount,
            ltv_to_date=amount,
            acquisition_cost=kwargs.get("acquisition_cost", 0),
            profit_to_date=amount - kwargs.get("acquisition_cost", 0),
            **{k: v for k, v in kwargs.items() if k not in ("acquisition_cost",) and hasattr(SubscriptionTracker, k)},
        )
        session.add(tracker)
        await session.commit()
        await session.refresh(tracker)
        return tracker

    if event_type == "renewal":
        existing.payments_count += 1
        existing.total_paid += amount
        existing.ltv_to_date = existing.total_paid
        existing.profit_to_date = existing.total_paid - existing.acquisition_cost
    elif event_type == "cancel":
        existing.status = "cancelled"
        existing.cancelled_at = datetime.now(timezone.utc)
    elif event_type == "refund":
        existing.total_paid -= amount
        existing.ltv_to_date = existing.total_paid
        existing.profit_to_date = existing.total_paid - existing.acquisition_cost

    await session.commit()
    await session.refresh(existing)
    return existing


# ── LTV Cohort Analysis ──────────────────────────────────────────────

async def compute_ltv_cohorts(session: AsyncSession) -> list[dict]:
    """Aggregate subscription data into monthly cohorts."""
    stmt = select(
        func.to_char(SubscriptionTracker.started_at, 'YYYY-MM').label("cohort_month"),
        SubscriptionTracker.offer_id,
        func.count(SubscriptionTracker.id).label("subscribers_count"),
        func.sum(
            func.cast(SubscriptionTracker.status == "active", type_=func.integer if False else None)
        ),
        func.avg(SubscriptionTracker.ltv_to_date).label("avg_ltv"),
        func.sum(SubscriptionTracker.total_paid).label("total_revenue"),
        func.avg(SubscriptionTracker.acquisition_cost).label("avg_acquisition_cost"),
    ).group_by("cohort_month", SubscriptionTracker.offer_id)

    # Simplified cohort query
    subs = (await session.execute(select(SubscriptionTracker))).scalars().all()

    cohort_map = {}
    for sub in subs:
        key = (sub.started_at.strftime("%Y-%m"), str(sub.offer_id))
        if key not in cohort_map:
            cohort_map[key] = {
                "cohort_month": key[0],
                "offer_id": key[1],
                "subscribers_count": 0,
                "active_count": 0,
                "churned_count": 0,
                "total_revenue": 0,
                "total_ltv": 0,
                "total_acq_cost": 0,
            }
        c = cohort_map[key]
        c["subscribers_count"] += 1
        if sub.status == "active":
            c["active_count"] += 1
        else:
            c["churned_count"] += 1
        c["total_revenue"] += float(sub.total_paid)
        c["total_ltv"] += float(sub.ltv_to_date)
        c["total_acq_cost"] += float(sub.acquisition_cost)

    results = []
    for c in cohort_map.values():
        n = c["subscribers_count"]
        avg_ltv = c["total_ltv"] / n if n > 0 else 0
        avg_acq = c["total_acq_cost"] / n if n > 0 else 0
        roi = (avg_ltv - avg_acq) / avg_acq if avg_acq > 0 else 0
        results.append({
            **c,
            "avg_ltv": round(avg_ltv, 2),
            "avg_acquisition_cost": round(avg_acq, 2),
            "roi": round(roi, 2),
        })

    results.sort(key=lambda x: x["cohort_month"], reverse=True)
    return results


# ── Revenue forecast ─────────────────────────────────────────────────

async def forecast_revenue(
    session: AsyncSession, months_ahead: int = 6,
) -> dict:
    """Simple revenue forecast based on current subscription base."""
    active_subs = (await session.execute(
        select(SubscriptionTracker).where(SubscriptionTracker.status == "active")
    )).scalars().all()

    if not active_subs:
        return {"monthly_recurring": 0, "forecast": []}

    total_mrr = sum(float(s.monthly_amount) for s in active_subs)
    avg_retention_rate = 0.85
    forecast = []
    projected_mrr = total_mrr

    for month in range(1, months_ahead + 1):
        projected_mrr *= avg_retention_rate
        forecast.append({
            "month": month,
            "projected_mrr": round(projected_mrr, 2),
            "projected_arr": round(projected_mrr * 12, 2),
            "active_subs_est": round(len(active_subs) * (avg_retention_rate ** month)),
        })

    return {
        "current_mrr": round(total_mrr, 2),
        "current_active_subs": len(active_subs),
        "forecast": forecast,
    }


# ── Summary ──────────────────────────────────────────────────────────

async def get_ltv_summary(session: AsyncSession) -> dict:
    total_tiers = (await session.execute(select(func.count(OfferTier.id)))).scalar() or 0
    total_ht = (await session.execute(select(func.count(HighTicketOffer.id)))).scalar() or 0
    total_chains = (await session.execute(select(func.count(BackendOfferChain.id)))).scalar() or 0
    total_subs = (await session.execute(select(func.count(SubscriptionTracker.id)))).scalar() or 0
    active_subs = (await session.execute(
        select(func.count(SubscriptionTracker.id)).where(SubscriptionTracker.status == "active")
    )).scalar() or 0

    rev_row = (await session.execute(
        select(func.sum(SubscriptionTracker.total_paid))
    )).scalar() or 0

    avg_ltv_row = (await session.execute(
        select(func.avg(SubscriptionTracker.ltv_to_date))
    )).scalar() or 0

    return {
        "offer_tiers": total_tiers,
        "high_ticket_offers": total_ht,
        "offer_chains": total_chains,
        "total_subscribers": total_subs,
        "active_subscribers": active_subs,
        "total_subscription_revenue": round(float(rev_row), 2),
        "avg_ltv": round(float(avg_ltv_row), 2),
    }

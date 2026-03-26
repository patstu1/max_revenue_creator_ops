import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.affiliate_link import AffiliateLink
from app.models.click_event import ClickEvent
from app.models.conversion_event import ConversionEvent
from app.models.enums import OfferRotationStrategy
from app.models.niche import Niche
from app.models.offer import Offer
from app.models.offer_rotation import OfferPerformanceSnapshot, OfferRotationRule
from app.models.post import Post
from app.models.post_metric import PostMetric
from app.models.revenue_event import RevenueEvent

logger = structlog.get_logger()


async def create_rotation_rule(
    session: AsyncSession,
    *,
    niche_id: uuid.UUID | None,
    platform_id: uuid.UUID | None,
    strategy: str,
    min_impressions_before_rotate: int,
    fatigue_threshold_pct: float,
    fatigue_window_days: int,
    is_active: bool,
    config: dict,
) -> OfferRotationRule:
    rule = OfferRotationRule(
        id=uuid.uuid4(),
        niche_id=niche_id,
        platform_id=platform_id,
        strategy=strategy,
        min_impressions_before_rotate=min_impressions_before_rotate,
        fatigue_threshold_pct=fatigue_threshold_pct,
        fatigue_window_days=fatigue_window_days,
        is_active=is_active,
        config=config,
    )
    session.add(rule)
    await session.commit()
    await session.refresh(rule)
    return rule


async def update_rotation_rule(
    session: AsyncSession,
    rule_id: uuid.UUID,
    **kwargs,
) -> OfferRotationRule | None:
    stmt = select(OfferRotationRule).where(OfferRotationRule.id == rule_id)
    result = await session.execute(stmt)
    rule = result.scalar_one_or_none()
    if rule is None:
        return None

    for key, value in kwargs.items():
        if value is not None and hasattr(rule, key):
            setattr(rule, key, value)

    await session.commit()
    await session.refresh(rule)
    return rule


async def list_rotation_rules(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[OfferRotationRule], int]:
    count_stmt = select(func.count(OfferRotationRule.id))
    total = (await session.execute(count_stmt)).scalar() or 0

    data_stmt = (
        select(OfferRotationRule)
        .order_by(desc(OfferRotationRule.created_at))
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await session.execute(data_stmt)
    return result.scalars().all(), total


async def get_rotation_rule(
    session: AsyncSession, rule_id: uuid.UUID
) -> OfferRotationRule | None:
    stmt = select(OfferRotationRule).where(OfferRotationRule.id == rule_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def compute_offer_epc_rankings(
    session: AsyncSession,
    niche_id: uuid.UUID | None = None,
    platform_id: uuid.UUID | None = None,
    lookback_days: int = 30,
) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

    clicks_stmt = (
        select(
            AffiliateLink.offer_id,
            func.count(ClickEvent.id).label("click_count"),
        )
        .join(ClickEvent, ClickEvent.affiliate_link_id == AffiliateLink.id)
        .where(ClickEvent.clicked_at >= cutoff)
        .group_by(AffiliateLink.offer_id)
    )

    conversions_stmt = (
        select(
            ConversionEvent.offer_id,
            func.count(ConversionEvent.id).label("conversion_count"),
        )
        .where(ConversionEvent.converted_at >= cutoff)
        .group_by(ConversionEvent.offer_id)
    )

    revenue_stmt = (
        select(
            RevenueEvent.offer_id,
            func.coalesce(func.sum(RevenueEvent.amount), Decimal("0")).label("total_revenue"),
        )
        .where(RevenueEvent.recorded_at >= cutoff)
        .group_by(RevenueEvent.offer_id)
    )

    impressions_stmt = (
        select(
            Offer.id.label("offer_id"),
            func.coalesce(func.sum(PostMetric.impressions), 0).label("total_impressions"),
        )
        .join(Post, Post.content_package_id.isnot(None))
        .join(PostMetric, PostMetric.post_id == Post.id)
        .outerjoin(
            AffiliateLink,
            (AffiliateLink.offer_id == Offer.id) & (AffiliateLink.post_id == Post.id),
        )
        .where(PostMetric.collected_at >= cutoff)
        .where(AffiliateLink.id.isnot(None))
        .group_by(Offer.id)
    )

    clicks_result = {
        str(r[0]): r[1] for r in (await session.execute(clicks_stmt)).all()
    }
    conversions_result = {
        str(r[0]): r[1] for r in (await session.execute(conversions_stmt)).all()
    }
    revenue_result = {
        str(r[0]): float(r[1]) for r in (await session.execute(revenue_stmt)).all()
    }

    offers_stmt = select(Offer).where(Offer.is_active == True)
    if niche_id:
        offers_stmt = offers_stmt.where(Offer.niche_id == niche_id)

    offers = (await session.execute(offers_stmt)).scalars().all()

    rankings = []
    for offer in offers:
        oid = str(offer.id)
        clicks = clicks_result.get(oid, 0)
        conversions = conversions_result.get(oid, 0)
        revenue = revenue_result.get(oid, 0.0)

        epc = revenue / max(1, clicks)
        cvr = (conversions / max(1, clicks)) * 100
        ctr = 0.0

        niche_name = None
        if offer.niche_id:
            niche_row = await session.execute(
                select(Niche.name).where(Niche.id == offer.niche_id)
            )
            niche_name = niche_row.scalar_one_or_none()

        rankings.append({
            "offer_id": offer.id,
            "offer_name": offer.name,
            "niche_name": niche_name,
            "impressions": 0,
            "clicks": clicks,
            "conversions": conversions,
            "revenue": revenue,
            "epc": epc,
            "cvr": cvr,
            "ctr": ctr,
            "fatigue_detected": False,
            "recommended": False,
        })

    rankings.sort(key=lambda x: x["epc"], reverse=True)

    if rankings:
        rankings[0]["recommended"] = True

    return rankings


async def run_offer_rotation_cycle(session: AsyncSession) -> list[dict]:
    stmt = select(OfferRotationRule).where(OfferRotationRule.is_active == True)
    result = await session.execute(stmt)
    rules = result.scalars().all()

    all_results = []

    for rule in rules:
        try:
            rankings = await compute_offer_epc_rankings(
                session,
                niche_id=rule.niche_id,
                platform_id=rule.platform_id,
                lookback_days=rule.fatigue_window_days * 2,
            )

            prior_snapshots = await _get_prior_snapshots(session, rule.id)

            for ranking in rankings:
                prior_epc = prior_snapshots.get(str(ranking["offer_id"]))
                fatigue = False
                recommended_action = None

                if prior_epc is not None and prior_epc > 0:
                    decline_pct = ((prior_epc - ranking["epc"]) / prior_epc) * 100
                    if decline_pct >= rule.fatigue_threshold_pct:
                        fatigue = True
                        recommended_action = "rotate_out"
                        ranking["fatigue_detected"] = True

                snapshot = OfferPerformanceSnapshot(
                    id=uuid.uuid4(),
                    rotation_rule_id=rule.id,
                    offer_id=ranking["offer_id"],
                    niche_id=rule.niche_id,
                    platform_id=rule.platform_id,
                    impressions=ranking["impressions"],
                    clicks=ranking["clicks"],
                    conversions=ranking["conversions"],
                    revenue=ranking["revenue"],
                    epc=ranking["epc"],
                    cvr=ranking["cvr"],
                    ctr=ranking["ctr"],
                    prior_epc=prior_epc,
                    fatigue_detected=fatigue,
                    recommended_action=recommended_action,
                )
                session.add(snapshot)

            await session.commit()

            all_results.append({
                "rule_id": str(rule.id),
                "niche_id": str(rule.niche_id) if rule.niche_id else None,
                "strategy": rule.strategy,
                "offers_evaluated": len(rankings),
                "fatigue_detected": sum(1 for r in rankings if r.get("fatigue_detected")),
                "top_offer": rankings[0]["offer_name"] if rankings else None,
                "top_epc": rankings[0]["epc"] if rankings else 0,
            })

        except Exception as e:
            logger.error(
                "offer_rotation_rule_error",
                rule_id=str(rule.id),
                error=str(e),
            )
            all_results.append({
                "rule_id": str(rule.id),
                "error": str(e),
            })

    return all_results


async def _get_prior_snapshots(
    session: AsyncSession, rule_id: uuid.UUID
) -> dict[str, float]:
    stmt = (
        select(
            OfferPerformanceSnapshot.offer_id,
            OfferPerformanceSnapshot.epc,
        )
        .where(OfferPerformanceSnapshot.rotation_rule_id == rule_id)
        .order_by(desc(OfferPerformanceSnapshot.snapshot_at))
        .limit(50)
    )
    result = await session.execute(stmt)
    rows = result.all()

    seen: dict[str, float] = {}
    for row in rows:
        oid = str(row[0])
        if oid not in seen:
            seen[oid] = float(row[1])
    return seen


async def get_best_offer_for_niche(
    session: AsyncSession,
    niche_id: uuid.UUID,
    strategy: str = OfferRotationStrategy.HIGHEST_EPC.value,
) -> dict | None:
    rankings = await compute_offer_epc_rankings(
        session, niche_id=niche_id, lookback_days=14
    )

    if not rankings:
        return None

    if strategy == OfferRotationStrategy.HIGHEST_EPC.value:
        return rankings[0]
    elif strategy == OfferRotationStrategy.HIGHEST_CVR.value:
        rankings.sort(key=lambda x: x["cvr"], reverse=True)
        return rankings[0]
    elif strategy == OfferRotationStrategy.ROUND_ROBIN.value:
        import random
        return random.choice(rankings)
    elif strategy == OfferRotationStrategy.WEIGHTED_RANDOM.value:
        import random
        total_epc = sum(r["epc"] for r in rankings) or 1
        weights = [r["epc"] / total_epc for r in rankings]
        return random.choices(rankings, weights=weights, k=1)[0]

    return rankings[0]


async def list_performance_snapshots(
    session: AsyncSession,
    rule_id: uuid.UUID | None = None,
    offer_id: uuid.UUID | None = None,
    page: int = 1,
    per_page: int = 50,
) -> tuple[list[OfferPerformanceSnapshot], int]:
    count_stmt = select(func.count(OfferPerformanceSnapshot.id))
    data_stmt = select(OfferPerformanceSnapshot).order_by(
        desc(OfferPerformanceSnapshot.snapshot_at)
    )

    if rule_id:
        count_stmt = count_stmt.where(OfferPerformanceSnapshot.rotation_rule_id == rule_id)
        data_stmt = data_stmt.where(OfferPerformanceSnapshot.rotation_rule_id == rule_id)
    if offer_id:
        count_stmt = count_stmt.where(OfferPerformanceSnapshot.offer_id == offer_id)
        data_stmt = data_stmt.where(OfferPerformanceSnapshot.offer_id == offer_id)

    total = (await session.execute(count_stmt)).scalar() or 0
    data_stmt = data_stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(data_stmt)
    return result.scalars().all(), total

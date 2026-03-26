"""Additional revenue-maximizing Celery tasks.

- Auto-promote winners to paid ads
- Postback webhook handler for affiliate networks
- Revenue dashboard rollup
- Affiliate link auto-rotation on fatigue
- Cross-platform content syndication
"""
import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import structlog
from celery import shared_task
from sqlalchemy import desc, func, select

from app.database import AsyncSessionLocal
from app.models.ad_campaign import AdPlatformAccount
from app.models.affiliate_link import AffiliateLink
from app.models.click_event import ClickEvent
from app.models.content_package import ContentPackage
from app.models.conversion_event import ConversionEvent
from app.models.offer import Offer
from app.models.offer_rotation import OfferRotationRule
from app.models.post import Post
from app.models.revenue_event import RevenueEvent
from app.services.feature_flags import get_flag
from app.services.paid_ads_engine import promote_winner_to_ad

logger = structlog.get_logger()


def _run_async(coro_fn):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, coro_fn())
                return future.result()
        return loop.run_until_complete(coro_fn())
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro_fn())
        finally:
            loop.close()


# ─────────────────────────────────────────────────────────────────────────────
# 1. AUTO-PROMOTE WINNERS TO ADS
# ─────────────────────────────────────────────────────────────────────────────


@shared_task(name="revenue.auto_promote_winners", bind=True, max_retries=2, default_retry_delay=300)
def auto_promote_winners_task(self):
    """Auto-promote top-performing organic posts to paid ad campaigns."""
    try:
        result = _run_async(_auto_promote_winners)
        logger.info("auto_promote_winners_completed", promoted=result.get("promoted_count", 0))
        return result
    except Exception as exc:
        logger.error("auto_promote_winners_failed", error=str(exc))
        raise self.retry(exc=exc)


async def _auto_promote_winners() -> dict:
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "paid_ads")
        if not enabled:
            return {"skipped": True, "reason": "paid_ads flag disabled"}

        # Find posts with high engagement + revenue in last 7 days
        cutoff = datetime.now(timezone.utc) - timedelta(days=7)

        stmt = (
            select(
                Post.id,
                Post.content_package_id,
                func.count(ClickEvent.id).label("clicks"),
                func.sum(RevenueEvent.amount).label("revenue"),
            )
            .join(ClickEvent, ClickEvent.post_id == Post.id, isouter=True)
            .join(RevenueEvent, RevenueEvent.post_id == Post.id, isouter=True)
            .where(Post.posted_at >= cutoff)
            .group_by(Post.id, Post.content_package_id)
            .having(func.count(ClickEvent.id) > 50)
            .order_by(desc(func.sum(RevenueEvent.amount)))
            .limit(10)
        )
        result = await session.execute(stmt)
        winners = result.all()

        # Get available ad platform accounts
        accounts = await session.execute(
            select(AdPlatformAccount).where(AdPlatformAccount.is_active == True).limit(5)
        )
        platform_accounts = accounts.scalars().all()
        if not platform_accounts:
            return {"promoted_count": 0, "reason": "no_active_platform_accounts"}

        promoted = []
        for winner in winners:
            # Skip if already promoted
            from app.models.ad_campaign import AdCampaign
            existing = await session.execute(
                select(AdCampaign).where(AdCampaign.source_post_id == winner.id)
            )
            if existing.scalar_one_or_none():
                continue

            # Promote using first available account
            try:
                campaign = await promote_winner_to_ad(
                    session,
                    post_id=winner.id,
                    ad_platform_account_id=platform_accounts[0].id,
                    daily_budget=20.0,
                    target_roas=2.5,
                )
                promoted.append({
                    "post_id": str(winner.id),
                    "campaign_id": str(campaign.id),
                    "revenue_7d": float(winner.revenue or 0),
                })
            except Exception as e:
                logger.warning("promote_winner_failed", post_id=str(winner.id), error=str(e))
                continue

        return {"promoted_count": len(promoted), "promoted": promoted}


# ─────────────────────────────────────────────────────────────────────────────
# 2. REVENUE DASHBOARD ROLLUP
# ─────────────────────────────────────────────────────────────────────────────


@shared_task(name="revenue.dashboard_rollup", bind=True, max_retries=1)
def revenue_dashboard_rollup_task(self):
    """Calculate and cache revenue KPIs for dashboard display."""
    try:
        result = _run_async(_revenue_dashboard_rollup)
        return result
    except Exception as exc:
        raise self.retry(exc=exc)


async def _revenue_dashboard_rollup() -> dict:
    async with AsyncSessionLocal() as session:
        now = datetime.now(timezone.utc)
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = day_start - timedelta(days=7)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        # Revenue aggregates
        def revenue_since(cutoff):
            return select(func.coalesce(func.sum(RevenueEvent.amount), 0)).where(
                RevenueEvent.created_at >= cutoff
            )

        day_revenue = (await session.execute(revenue_since(day_start))).scalar() or 0
        week_revenue = (await session.execute(revenue_since(week_start))).scalar() or 0
        month_revenue = (await session.execute(revenue_since(month_start))).scalar() or 0
        total_revenue = (await session.execute(select(func.coalesce(func.sum(RevenueEvent.amount), 0)))).scalar() or 0

        # Click/conversion aggregates
        def clicks_since(cutoff):
            return select(func.count(ClickEvent.id)).where(ClickEvent.created_at >= cutoff)

        day_clicks = (await session.execute(clicks_since(day_start))).scalar() or 0
        week_clicks = (await session.execute(clicks_since(week_start))).scalar() or 0

        def conversions_since(cutoff):
            return select(func.count(ConversionEvent.id)).where(ConversionEvent.created_at >= cutoff)

        day_conversions = (await session.execute(conversions_since(day_start))).scalar() or 0
        week_conversions = (await session.execute(conversions_since(week_start))).scalar() or 0

        # EPC by offer (top 10)
        epc_stmt = (
            select(
                Offer.id,
                Offer.name,
                func.count(ClickEvent.id).label("clicks"),
                func.sum(RevenueEvent.amount).label("revenue"),
            )
            .join(AffiliateLink, AffiliateLink.offer_id == Offer.id)
            .join(ClickEvent, ClickEvent.affiliate_link_id == AffiliateLink.id, isouter=True)
            .join(RevenueEvent, RevenueEvent.affiliate_link_id == AffiliateLink.id, isouter=True)
            .where(ClickEvent.created_at >= week_start)
            .group_by(Offer.id, Offer.name)
            .having(func.count(ClickEvent.id) > 0)
            .order_by(desc(func.sum(RevenueEvent.amount) / func.nullif(func.count(ClickEvent.id), 0)))
            .limit(10)
        )
        epc_result = await session.execute(epc_stmt)
        top_offers = [
            {
                "offer_id": str(row.id),
                "offer_name": row.name,
                "clicks": row.clicks,
                "revenue": float(row.revenue or 0),
                "epc": round(float(row.revenue or 0) / row.clicks, 4) if row.clicks else 0,
            }
            for row in epc_result.all()
        ]

        rollup = {
            "calculated_at": now.isoformat(),
            "today": {"revenue": float(day_revenue), "clicks": day_clicks, "conversions": day_conversions},
            "last_7d": {"revenue": float(week_revenue), "clicks": week_clicks, "conversions": week_conversions},
            "mtd": {"revenue": float(month_revenue)},
            "all_time": {"revenue": float(total_revenue)},
            "top_offers_7d": top_offers,
        }

        # Cache to Redis for fast dashboard access
        from app.redis_client import redis_client
        await redis_client.set("revenue:dashboard:rollup", __import__("json").dumps(rollup), ex=300)

        logger.info("revenue_dashboard_rollup_completed", today_revenue=day_revenue)
        return rollup


# ─────────────────────────────────────────────────────────────────────────────
# 3. AFFILIATE FATIGUE AUTO-ROTATION
# ─────────────────────────────────────────────────────────────────────────────


@shared_task(name="revenue.check_affiliate_fatigue", bind=True, max_retries=1)
def check_affiliate_fatigue_task(self):
    """Detect affiliate link fatigue and auto-rotate to fresh offers."""
    try:
        result = _run_async(_check_affiliate_fatigue)
        return result
    except Exception as exc:
        raise self.retry(exc=exc)


async def _check_affiliate_fatigue() -> dict:
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "optimization_engine")
        if not enabled:
            return {"skipped": True}

        # Find links with declining CTR over last 3 days vs previous 3 days
        now = datetime.now(timezone.utc)
        recent_start = now - timedelta(days=3)
        previous_start = now - timedelta(days=6)

        stmt = (
            select(
                AffiliateLink.id,
                AffiliateLink.offer_id,
                AffiliateLink.post_id,
                func.count(ClickEvent.id).label("recent_clicks"),
            )
            .join(ClickEvent, ClickEvent.affiliate_link_id == AffiliateLink.id)
            .where(ClickEvent.created_at >= recent_start)
            .group_by(AffiliateLink.id, AffiliateLink.offer_id, AffiliateLink.post_id)
        )
        result = await session.execute(stmt)
        links = result.all()

        rotated = []
        for link in links:
            # Get previous period clicks
            prev_stmt = select(func.count(ClickEvent.id)).where(
                ClickEvent.affiliate_link_id == link.id,
                ClickEvent.created_at >= previous_start,
                ClickEvent.created_at < recent_start,
            )
            prev_clicks = (await session.execute(prev_stmt)).scalar() or 1

            # If recent clicks < 50% of previous, consider fatigued
            if link.recent_clicks < (prev_clicks * 0.5) and prev_clicks > 10:
                # Find best alternative offer
                from app.services.offer_rotation_engine import compute_offer_epc_rankings
                rankings = await compute_offer_epc_rankings(session, lookback_days=7)
                for rank in rankings:
                    if str(rank["offer_id"]) != str(link.offer_id):
                        # Update link to new offer
                        link.offer_id = rank["offer_id"]
                        rotated.append({
                            "link_id": str(link.id),
                            "new_offer_id": str(rank["offer_id"]),
                            "reason": "fatigue_detected",
                        })
                        break

        if rotated:
            await session.commit()

        return {"fatigued_count": len(rotated), "rotated": rotated}


# ─────────────────────────────────────────────────────────────────────────────
# 4. OFFER SYNC FROM NETWORKS (placeholder for integrations)
# ─────────────────────────────────────────────────────────────────────────────


@shared_task(name="revenue.sync_offers_from_networks", bind=True, max_retries=2)
def sync_offers_from_networks_task(self):
    """Sync active offers from affiliate networks (placeholder for API integrations)."""
    # Placeholder for ClickBank, Impact, Rakuten, etc API sync
    logger.info("offer_sync_placeholder", networks=["clickbank", "impact", "rakuten"])
    return {"status": "placeholder", "message": "Implement network-specific API integrations"}

"""Paid Amplification Engine service.

Handles winner-to-ad conversion, campaign management, ROAS tracking,
auto-scaling, and auto-killing underperformers.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ad_campaign import (
    AdCampaign, AdCreative, AdPerformanceSnapshot, AdPlatformAccount,
    AdSet, AdSpendRecord,
)
from app.models.post import Post

logger = structlog.get_logger()


# ── Platform account management ──────────────────────────────────────

async def list_ad_platform_accounts(
    session: AsyncSession, platform: Optional[str] = None,
) -> list[AdPlatformAccount]:
    stmt = select(AdPlatformAccount).where(AdPlatformAccount.is_active == True)
    if platform:
        stmt = stmt.where(AdPlatformAccount.platform == platform)
    stmt = stmt.order_by(AdPlatformAccount.created_at.desc())
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def create_ad_platform_account(session: AsyncSession, **kwargs) -> AdPlatformAccount:
    account = AdPlatformAccount(id=uuid.uuid4(), **kwargs)
    session.add(account)
    await session.commit()
    await session.refresh(account)
    return account


# ── Winner → Ad Campaign conversion ─────────────────────────────────

async def promote_winner_to_ad(
    session: AsyncSession,
    post_id: uuid.UUID,
    ad_platform_account_id: uuid.UUID,
    daily_budget: float = 20.0,
    target_roas: float = 3.0,
    targeting: Optional[dict] = None,
) -> AdCampaign:
    """Take a winning organic post and create an ad campaign from it."""
    post = (await session.execute(select(Post).where(Post.id == post_id))).scalar_one_or_none()
    if not post:
        raise ValueError("Post not found")

    platform_account = (await session.execute(
        select(AdPlatformAccount).where(AdPlatformAccount.id == ad_platform_account_id)
    )).scalar_one_or_none()
    if not platform_account:
        raise ValueError("Ad platform account not found")

    # Resolve niche/offer from content_package since Post doesn't carry them directly
    niche_name = None
    resolved_offer_id = None
    resolved_variant_id = None
    if post.content_package_id:
        from app.models.content_package import ContentPackage
        from app.models.niche import Niche
        from app.models.content_variant import ContentVariant
        pkg = (await session.execute(
            select(ContentPackage).where(ContentPackage.id == post.content_package_id)
        )).scalar_one_or_none()
        if pkg:
            resolved_offer_id = pkg.offer_id
            if pkg.niche_id:
                niche = (await session.execute(
                    select(Niche).where(Niche.id == pkg.niche_id)
                )).scalar_one_or_none()
                niche_name = niche.name if niche else None
            # Get first variant for creative source
            variant = (await session.execute(
                select(ContentVariant).where(ContentVariant.package_id == pkg.id).limit(1)
            )).scalar_one_or_none()
            if variant:
                resolved_variant_id = variant.id

    campaign = AdCampaign(
        id=uuid.uuid4(),
        ad_platform_account_id=ad_platform_account_id,
        platform=platform_account.platform,
        campaign_name=f"Winner Amplify — {str(post_id)[:8]}",
        campaign_objective="conversions",
        status="draft",
        daily_budget=daily_budget,
        niche=niche_name,
        offer_id=resolved_offer_id,
        source_content_variant_id=resolved_variant_id,
        source_post_id=post_id,
        target_roas=target_roas,
        auto_scale_enabled=True,
        auto_kill_enabled=True,
        kill_threshold_roas=1.0,
        scale_threshold_roas=target_roas,
        scale_increment_pct=20.0,
        max_daily_budget=daily_budget * 25,
        targeting_json=targeting or {},
    )
    session.add(campaign)

    ad_set = AdSet(
        id=uuid.uuid4(),
        campaign_id=campaign.id,
        ad_set_name=f"Default Ad Set",
        status="draft",
        daily_budget=daily_budget,
        bid_strategy="lowest_cost",
        targeting_json=targeting or {},
    )
    session.add(ad_set)

    creative = AdCreative(
        id=uuid.uuid4(),
        campaign_id=campaign.id,
        ad_set_id=ad_set.id,
        creative_name=f"Organic Winner Creative",
        creative_type="video",
        source_content_variant_id=resolved_variant_id,
        status="draft",
    )
    session.add(creative)

    await session.commit()
    await session.refresh(campaign)
    logger.info("winner_promoted_to_ad", post_id=str(post_id), campaign_id=str(campaign.id))
    return campaign


# ── Campaign CRUD ────────────────────────────────────────────────────

async def list_campaigns(
    session: AsyncSession,
    platform: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
) -> list[AdCampaign]:
    stmt = select(AdCampaign)
    if platform:
        stmt = stmt.where(AdCampaign.platform == platform)
    if status:
        stmt = stmt.where(AdCampaign.status == status)
    stmt = stmt.order_by(desc(AdCampaign.created_at)).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_campaign(session: AsyncSession, campaign_id: uuid.UUID) -> AdCampaign:
    result = await session.execute(select(AdCampaign).where(AdCampaign.id == campaign_id))
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise ValueError("Campaign not found")
    return campaign


async def update_campaign_status(
    session: AsyncSession, campaign_id: uuid.UUID, new_status: str,
) -> AdCampaign:
    campaign = await get_campaign(session, campaign_id)
    campaign.status = new_status
    if new_status == "active" and not campaign.started_at:
        campaign.started_at = datetime.now(timezone.utc)
    if new_status in ("paused", "ended"):
        campaign.ended_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(campaign)
    return campaign


# ── Spend tracking ───────────────────────────────────────────────────

async def record_spend(session: AsyncSession, **kwargs) -> AdSpendRecord:
    record = AdSpendRecord(id=uuid.uuid4(), **kwargs)
    if record.clicks and record.clicks > 0:
        record.cpc = record.spend / record.clicks
        record.ctr = record.clicks / max(record.impressions, 1) * 100
    if record.impressions and record.impressions > 0:
        record.cpm = (record.spend / record.impressions) * 1000
    if record.spend and record.spend > 0:
        record.roas = record.revenue / record.spend
        if record.conversions > 0:
            record.cost_per_conversion = record.spend / record.conversions
    session.add(record)
    await session.commit()
    return record


# ── ROAS evaluation + auto-scaling ───────────────────────────────────

async def evaluate_campaign_roas(
    session: AsyncSession, campaign_id: uuid.UUID, lookback_days: int = 7,
) -> dict:
    """Calculate ROAS and generate scaling recommendation."""
    campaign = await get_campaign(session, campaign_id)
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

    stmt = select(
        func.sum(AdSpendRecord.spend).label("total_spend"),
        func.sum(AdSpendRecord.revenue).label("total_revenue"),
        func.sum(AdSpendRecord.clicks).label("total_clicks"),
        func.sum(AdSpendRecord.conversions).label("total_conversions"),
        func.sum(AdSpendRecord.impressions).label("total_impressions"),
    ).where(
        AdSpendRecord.campaign_id == campaign_id,
        AdSpendRecord.date >= cutoff,
    )
    row = (await session.execute(stmt)).one()

    total_spend = float(row.total_spend or 0)
    total_revenue = float(row.total_revenue or 0)
    total_clicks = int(row.total_clicks or 0)
    total_conversions = int(row.total_conversions or 0)
    total_impressions = int(row.total_impressions or 0)
    roas = total_revenue / total_spend if total_spend > 0 else 0
    profit = total_revenue - total_spend

    recommendation = "hold"
    new_budget = campaign.daily_budget

    if total_spend < 10:
        recommendation = "insufficient_data"
    elif roas >= campaign.scale_threshold_roas and campaign.auto_scale_enabled:
        increment = campaign.daily_budget * (campaign.scale_increment_pct / 100)
        new_budget = min(campaign.daily_budget + increment, campaign.max_daily_budget)
        recommendation = "scale_up"
    elif roas < campaign.kill_threshold_roas and campaign.auto_kill_enabled and total_spend > 50:
        recommendation = "kill"
        new_budget = 0

    snapshot = AdPerformanceSnapshot(
        id=uuid.uuid4(),
        campaign_id=campaign_id,
        snapshot_date=datetime.now(timezone.utc),
        total_spend=total_spend,
        total_impressions=total_impressions,
        total_clicks=total_clicks,
        total_conversions=total_conversions,
        total_revenue=total_revenue,
        roas=round(roas, 2),
        avg_cpc=round(total_spend / max(total_clicks, 1), 2),
        avg_cpm=round((total_spend / max(total_impressions, 1)) * 1000, 2),
        avg_ctr=round(total_clicks / max(total_impressions, 1) * 100, 2),
        profit=round(profit, 2),
        is_profitable=profit > 0,
        recommendation=recommendation,
    )
    session.add(snapshot)
    await session.commit()

    logger.info(
        "campaign_roas_evaluated",
        campaign_id=str(campaign_id),
        roas=round(roas, 2),
        recommendation=recommendation,
    )

    return {
        "campaign_id": str(campaign_id),
        "lookback_days": lookback_days,
        "total_spend": round(total_spend, 2),
        "total_revenue": round(total_revenue, 2),
        "roas": round(roas, 2),
        "profit": round(profit, 2),
        "total_clicks": total_clicks,
        "total_conversions": total_conversions,
        "recommendation": recommendation,
        "current_daily_budget": campaign.daily_budget,
        "suggested_daily_budget": round(new_budget, 2),
    }


async def auto_manage_campaigns(session: AsyncSession) -> list[dict]:
    """Run ROAS evaluation on all active campaigns and apply auto-scale/kill rules."""
    active = await list_campaigns(session, status="active", limit=200)
    results = []
    for campaign in active:
        try:
            result = await evaluate_campaign_roas(session, campaign.id)
            if result["recommendation"] == "scale_up":
                campaign.daily_budget = result["suggested_daily_budget"]
                await session.commit()
                result["action_taken"] = "budget_increased"
            elif result["recommendation"] == "kill":
                campaign.status = "paused"
                campaign.ended_at = datetime.now(timezone.utc)
                await session.commit()
                result["action_taken"] = "campaign_paused"
            else:
                result["action_taken"] = "none"
            results.append(result)
        except Exception as e:
            logger.error("auto_manage_error", campaign_id=str(campaign.id), error=str(e))
            results.append({"campaign_id": str(campaign.id), "error": str(e)})
    return results


# ── Summary ──────────────────────────────────────────────────────────

async def get_ads_summary(session: AsyncSession) -> dict:
    total_campaigns = (await session.execute(select(func.count(AdCampaign.id)))).scalar() or 0
    active_campaigns = (await session.execute(
        select(func.count(AdCampaign.id)).where(AdCampaign.status == "active")
    )).scalar() or 0

    spend_row = (await session.execute(
        select(
            func.sum(AdSpendRecord.spend).label("total_spend"),
            func.sum(AdSpendRecord.revenue).label("total_revenue"),
            func.sum(AdSpendRecord.conversions).label("total_conversions"),
        )
    )).one()

    total_spend = float(spend_row.total_spend or 0)
    total_revenue = float(spend_row.total_revenue or 0)

    return {
        "total_campaigns": total_campaigns,
        "active_campaigns": active_campaigns,
        "total_ad_spend": round(total_spend, 2),
        "total_ad_revenue": round(total_revenue, 2),
        "overall_roas": round(total_revenue / total_spend, 2) if total_spend > 0 else 0,
        "total_ad_conversions": int(spend_row.total_conversions or 0),
        "profit": round(total_revenue - total_spend, 2),
    }

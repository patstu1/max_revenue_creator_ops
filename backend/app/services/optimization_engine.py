import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import structlog
from sqlalchemy import case, desc, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.affiliate_link import AffiliateLink
from app.models.asset_template import AssetTemplate
from app.models.click_event import ClickEvent
from app.models.content_package import ContentPackage
from app.models.content_variant import ContentVariant
from app.models.conversion_event import ConversionEvent
from app.models.enums import (
    OptimizationRecommendationStatus,
    OptimizationRecommendationType,
    OptimizationRunStatus,
    OptimizationRunType,
)
from app.models.niche import Niche
from app.models.offer import Offer
from app.models.optimization_recommendation import OptimizationRecommendation
from app.models.optimization_run import OptimizationRun
from app.models.platform import Platform
from app.models.post import Post
from app.models.post_metric import PostMetric
from app.models.revenue_event import RevenueEvent
from app.models.trend_item import TrendItem

logger = structlog.get_logger()

LOOKBACK_DAYS = 30
MIN_POSTS_FOR_RANKING = 3
WINNER_PERCENTILE = 0.9
LOSER_PERCENTILE = 0.3
SATURATION_THRESHOLD = 10
TREND_DRIFT_DAYS = 7


async def run_nightly_optimization(
    session: AsyncSession,
    run_type: str = OptimizationRunType.NIGHTLY.value,
) -> OptimizationRun:
    run = OptimizationRun(
        id=uuid.uuid4(),
        run_type=run_type,
        status=OptimizationRunStatus.RUNNING.value,
        started_at=datetime.now(timezone.utc),
        metrics={},
        recommendations_count=0,
    )
    session.add(run)
    await session.flush()

    logger.info("optimization_run_started", run_id=str(run.id), run_type=run_type)

    try:
        metrics = {}
        all_recommendations: list[OptimizationRecommendation] = []

        hook_rankings = await _rank_hooks(session)
        metrics["hook_rankings_count"] = len(hook_rankings)

        cta_rankings = await _rank_cta_styles(session)
        metrics["cta_rankings_count"] = len(cta_rankings)

        template_rankings = await _rank_templates(session)
        metrics["template_rankings_count"] = len(template_rankings)

        niche_rankings = await _rank_niches(session)
        metrics["niche_rankings_count"] = len(niche_rankings)

        account_rankings = await _rank_accounts(session)
        metrics["account_rankings_count"] = len(account_rankings)

        platform_rankings = await _rank_platforms(session)
        metrics["platform_rankings_count"] = len(platform_rankings)

        winners = await _find_clone_winners(session, run.id)
        all_recommendations.extend(winners)
        metrics["clone_winner_count"] = len(winners)

        losers = await _find_loser_suppressions(session, run.id)
        all_recommendations.extend(losers)
        metrics["suppress_loser_count"] = len(losers)

        drift = await _detect_trend_drift(session, run.id)
        all_recommendations.extend(drift)
        metrics["trend_drift_count"] = len(drift)

        saturation = await _detect_saturation(session, run.id)
        all_recommendations.extend(saturation)
        metrics["saturation_warning_count"] = len(saturation)

        redistribute = await _generate_redistribution_recs(session, run.id)
        all_recommendations.extend(redistribute)
        metrics["redistribute_count"] = len(redistribute)

        for rec in all_recommendations:
            session.add(rec)

        metrics["rankings"] = {
            "hooks": hook_rankings[:10],
            "cta_styles": cta_rankings[:10],
            "templates": template_rankings[:10],
            "niches": niche_rankings[:10],
            "accounts": account_rankings[:10],
            "platforms": platform_rankings[:10],
        }

        run.metrics = metrics
        run.recommendations_count = len(all_recommendations)
        run.status = OptimizationRunStatus.COMPLETED.value
        run.completed_at = datetime.now(timezone.utc)

        await session.commit()
        await session.refresh(run)

        logger.info(
            "optimization_run_completed",
            run_id=str(run.id),
            recommendations=len(all_recommendations),
        )
        return run

    except Exception as e:
        run.status = OptimizationRunStatus.FAILED.value
        run.completed_at = datetime.now(timezone.utc)
        run.metrics = {"error": str(e)}
        await session.commit()
        logger.error("optimization_run_failed", run_id=str(run.id), error=str(e))
        raise


async def _rank_hooks(session: AsyncSession) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    stmt = (
        select(
            ContentPackage.hook,
            func.count(Post.id).label("post_count"),
            func.coalesce(func.avg(PostMetric.views), 0).label("avg_views"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
            func.coalesce(func.avg(PostMetric.click_count), 0).label("avg_clicks"),
        )
        .join(Post, Post.content_package_id == ContentPackage.id)
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .where(Post.posted_at >= cutoff)
        .group_by(ContentPackage.hook)
        .having(func.count(Post.id) >= MIN_POSTS_FOR_RANKING)
        .order_by(desc("avg_views"))
    )

    result = await session.execute(stmt)
    rows = result.all()

    rankings = []
    for i, row in enumerate(rows):
        hook_text = row[0] or ""
        rankings.append({
            "rank": i + 1,
            "hook": hook_text[:200],
            "post_count": row[1],
            "avg_views": float(row[2]),
            "avg_engagement": float(row[3]),
            "avg_clicks": float(row[4]),
            "composite_score": float(row[2]) * 0.5 + float(row[3]) * 30.0 + float(row[4]) * 5.0,
        })

    rankings.sort(key=lambda x: x["composite_score"], reverse=True)
    for i, r in enumerate(rankings):
        r["rank"] = i + 1

    return rankings


async def _rank_cta_styles(session: AsyncSession) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    stmt = (
        select(
            ContentPackage.cta_text,
            func.count(Post.id).label("post_count"),
            func.coalesce(func.avg(PostMetric.click_count), 0).label("avg_clicks"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
        )
        .join(Post, Post.content_package_id == ContentPackage.id)
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .where(Post.posted_at >= cutoff)
        .where(ContentPackage.cta_text.isnot(None))
        .group_by(ContentPackage.cta_text)
        .having(func.count(Post.id) >= MIN_POSTS_FOR_RANKING)
        .order_by(desc("avg_clicks"))
    )

    result = await session.execute(stmt)
    rows = result.all()

    rankings = []
    for i, row in enumerate(rows):
        cta = row[0] or ""
        rankings.append({
            "rank": i + 1,
            "cta_text": cta[:200],
            "post_count": row[1],
            "avg_clicks": float(row[2]),
            "avg_engagement": float(row[3]),
            "composite_score": float(row[2]) * 3.0 + float(row[3]) * 20.0,
        })

    rankings.sort(key=lambda x: x["composite_score"], reverse=True)
    for i, r in enumerate(rankings):
        r["rank"] = i + 1

    return rankings


async def _rank_templates(session: AsyncSession) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    stmt = (
        select(
            AssetTemplate.id,
            AssetTemplate.name,
            AssetTemplate.template_type,
            func.count(Post.id).label("post_count"),
            func.coalesce(func.avg(PostMetric.views), 0).label("avg_views"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
        )
        .join(
            ContentPackage,
            ContentPackage.id == Post.content_package_id,
        )
        .join(
            ContentVariant,
            ContentVariant.package_id == ContentPackage.id,
        )
        .join(
            AssetTemplate,
            AssetTemplate.id == func.cast(
                ContentVariant.extra_data["template_id"].as_string(),
                type_=text("uuid"),
            ),
            isouter=True,
        )
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .where(Post.posted_at >= cutoff)
        .where(AssetTemplate.id.isnot(None))
        .group_by(AssetTemplate.id, AssetTemplate.name, AssetTemplate.template_type)
        .having(func.count(Post.id) >= MIN_POSTS_FOR_RANKING)
        .order_by(desc("avg_views"))
    )

    try:
        result = await session.execute(stmt)
        rows = result.all()
    except Exception:
        return []

    rankings = []
    for i, row in enumerate(rows):
        rankings.append({
            "rank": i + 1,
            "template_id": str(row[0]),
            "template_name": row[1],
            "template_type": row[2],
            "post_count": row[3],
            "avg_views": float(row[4]),
            "avg_engagement": float(row[5]),
            "composite_score": float(row[4]) * 0.5 + float(row[5]) * 30.0,
        })

    rankings.sort(key=lambda x: x["composite_score"], reverse=True)
    for i, r in enumerate(rankings):
        r["rank"] = i + 1

    return rankings


async def _rank_niches(session: AsyncSession) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    stmt = (
        select(
            Niche.id,
            Niche.name,
            func.count(Post.id).label("post_count"),
            func.coalesce(func.avg(PostMetric.views), 0).label("avg_views"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
            func.coalesce(func.sum(RevenueEvent.amount), Decimal("0")).label("total_revenue"),
        )
        .join(ContentPackage, ContentPackage.niche_id == Niche.id)
        .join(Post, Post.content_package_id == ContentPackage.id)
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .outerjoin(RevenueEvent, RevenueEvent.post_id == Post.id)
        .where(Post.posted_at >= cutoff)
        .group_by(Niche.id, Niche.name)
        .having(func.count(Post.id) >= MIN_POSTS_FOR_RANKING)
        .order_by(desc("total_revenue"))
    )

    result = await session.execute(stmt)
    rows = result.all()

    rankings = []
    for i, row in enumerate(rows):
        rankings.append({
            "rank": i + 1,
            "niche_id": str(row[0]),
            "niche_name": row[1],
            "post_count": row[2],
            "avg_views": float(row[3]),
            "avg_engagement": float(row[4]),
            "total_revenue": float(row[5]),
            "composite_score": float(row[3]) * 0.3 + float(row[4]) * 20.0 + float(row[5]) * 1.0,
        })

    rankings.sort(key=lambda x: x["composite_score"], reverse=True)
    for i, r in enumerate(rankings):
        r["rank"] = i + 1

    return rankings


async def _rank_accounts(session: AsyncSession) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    stmt = (
        select(
            Account.id,
            Account.username,
            Account.stage,
            Account.health_score,
            func.count(Post.id).label("post_count"),
            func.coalesce(func.avg(PostMetric.views), 0).label("avg_views"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
            func.coalesce(func.sum(RevenueEvent.amount), Decimal("0")).label("total_revenue"),
        )
        .join(Post, Post.account_id == Account.id)
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .outerjoin(RevenueEvent, RevenueEvent.post_id == Post.id)
        .where(Post.posted_at >= cutoff)
        .where(Account.is_active == True)
        .group_by(Account.id, Account.username, Account.stage, Account.health_score)
        .having(func.count(Post.id) >= MIN_POSTS_FOR_RANKING)
        .order_by(desc("total_revenue"))
    )

    result = await session.execute(stmt)
    rows = result.all()

    rankings = []
    for i, row in enumerate(rows):
        rankings.append({
            "rank": i + 1,
            "account_id": str(row[0]),
            "username": row[1],
            "stage": row[2],
            "health_score": float(row[3]) if row[3] is not None else 0.0,
            "post_count": row[4],
            "avg_views": float(row[5]),
            "avg_engagement": float(row[6]),
            "total_revenue": float(row[7]),
            "composite_score": (
                float(row[5]) * 0.3
                + float(row[6]) * 20.0
                + float(row[7]) * 1.0
                + (float(row[3]) if row[3] else 0.0) * 0.5
            ),
        })

    rankings.sort(key=lambda x: x["composite_score"], reverse=True)
    for i, r in enumerate(rankings):
        r["rank"] = i + 1

    return rankings


async def _rank_platforms(session: AsyncSession) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    stmt = (
        select(
            Platform.id,
            Platform.name,
            func.count(Post.id).label("post_count"),
            func.coalesce(func.avg(PostMetric.views), 0).label("avg_views"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
            func.coalesce(func.sum(RevenueEvent.amount), Decimal("0")).label("total_revenue"),
        )
        .join(Post, Post.platform_id == Platform.id)
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .outerjoin(RevenueEvent, RevenueEvent.post_id == Post.id)
        .where(Post.posted_at >= cutoff)
        .group_by(Platform.id, Platform.name)
        .having(func.count(Post.id) >= MIN_POSTS_FOR_RANKING)
        .order_by(desc("total_revenue"))
    )

    result = await session.execute(stmt)
    rows = result.all()

    rankings = []
    for i, row in enumerate(rows):
        rankings.append({
            "rank": i + 1,
            "platform_id": str(row[0]),
            "platform_name": row[1],
            "post_count": row[2],
            "avg_views": float(row[3]),
            "avg_engagement": float(row[4]),
            "total_revenue": float(row[5]),
            "composite_score": float(row[3]) * 0.3 + float(row[4]) * 20.0 + float(row[5]) * 1.0,
        })

    rankings.sort(key=lambda x: x["composite_score"], reverse=True)
    for i, r in enumerate(rankings):
        r["rank"] = i + 1

    return rankings


async def _find_clone_winners(
    session: AsyncSession, run_id: uuid.UUID
) -> list[OptimizationRecommendation]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    stmt = (
        select(
            ContentPackage.id,
            ContentPackage.title,
            ContentPackage.hook,
            ContentPackage.niche_id,
            func.count(Post.id).label("post_count"),
            func.coalesce(func.avg(PostMetric.views), 0).label("avg_views"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
            func.coalesce(func.avg(PostMetric.click_count), 0).label("avg_clicks"),
            func.coalesce(func.sum(RevenueEvent.amount), Decimal("0")).label("total_revenue"),
        )
        .join(Post, Post.content_package_id == ContentPackage.id)
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .outerjoin(RevenueEvent, RevenueEvent.post_id == Post.id)
        .where(Post.posted_at >= cutoff)
        .group_by(ContentPackage.id, ContentPackage.title, ContentPackage.hook, ContentPackage.niche_id)
        .having(func.count(Post.id) >= MIN_POSTS_FOR_RANKING)
        .order_by(desc("avg_views"))
    )

    result = await session.execute(stmt)
    rows = result.all()

    if not rows:
        return []

    scores = [
        float(r[5]) * 0.5 + float(r[6]) * 30.0 + float(r[7]) * 5.0 + float(r[8]) * 2.0
        for r in rows
    ]

    if not scores:
        return []

    sorted_scores = sorted(scores, reverse=True)
    threshold_idx = max(0, int(len(sorted_scores) * (1 - WINNER_PERCENTILE)) - 1)
    threshold = sorted_scores[threshold_idx]

    recommendations = []
    for i, row in enumerate(rows):
        score = scores[i]
        if score >= threshold:
            rec = OptimizationRecommendation(
                id=uuid.uuid4(),
                run_id=run_id,
                recommendation_type=OptimizationRecommendationType.CLONE_WINNER.value,
                entity_type="content_package",
                entity_id=str(row[0]),
                title=f"Clone winner: {row[1][:100]}",
                description=(
                    f"This content package has avg {int(row[5])} views, "
                    f"{row[6]:.2f}% engagement, {int(row[7])} clicks, "
                    f"${float(row[8]):.2f} revenue across {row[4]} posts. "
                    f"Consider cloning to other platforms/accounts."
                ),
                priority=min(100, int(score / max(1, sorted_scores[0]) * 100)),
                score=score,
                action_data={
                    "content_package_id": str(row[0]),
                    "niche_id": str(row[3]) if row[3] else None,
                    "avg_views": float(row[5]),
                    "avg_engagement": float(row[6]),
                    "avg_clicks": float(row[7]),
                    "total_revenue": float(row[8]),
                    "post_count": row[4],
                    "action": "clone_winner",
                },
                status=OptimizationRecommendationStatus.PENDING.value,
            )
            recommendations.append(rec)

    return recommendations


async def _find_loser_suppressions(
    session: AsyncSession, run_id: uuid.UUID
) -> list[OptimizationRecommendation]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    stmt = (
        select(
            ContentPackage.id,
            ContentPackage.title,
            ContentPackage.niche_id,
            func.count(Post.id).label("post_count"),
            func.coalesce(func.avg(PostMetric.views), 0).label("avg_views"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
            func.coalesce(func.avg(PostMetric.click_count), 0).label("avg_clicks"),
        )
        .join(Post, Post.content_package_id == ContentPackage.id)
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .where(Post.posted_at >= cutoff)
        .group_by(ContentPackage.id, ContentPackage.title, ContentPackage.niche_id)
        .having(func.count(Post.id) >= MIN_POSTS_FOR_RANKING)
        .order_by("avg_views")
    )

    result = await session.execute(stmt)
    rows = result.all()

    if not rows:
        return []

    scores = [
        float(r[4]) * 0.5 + float(r[5]) * 30.0 + float(r[6]) * 5.0
        for r in rows
    ]

    sorted_scores = sorted(scores)
    threshold_idx = min(len(sorted_scores) - 1, int(len(sorted_scores) * LOSER_PERCENTILE))
    threshold = sorted_scores[threshold_idx]

    recommendations = []
    for i, row in enumerate(rows):
        score = scores[i]
        if score <= threshold and score < sorted_scores[threshold_idx]:
            rec = OptimizationRecommendation(
                id=uuid.uuid4(),
                run_id=run_id,
                recommendation_type=OptimizationRecommendationType.SUPPRESS_LOSER.value,
                entity_type="content_package",
                entity_id=str(row[0]),
                title=f"Suppress underperformer: {row[1][:100]}",
                description=(
                    f"This content package has only avg {int(row[4])} views, "
                    f"{row[5]:.2f}% engagement, {int(row[6])} clicks "
                    f"across {row[3]} posts. Consider deprioritizing or removing from rotation."
                ),
                priority=max(1, 100 - int(score)),
                score=score,
                action_data={
                    "content_package_id": str(row[0]),
                    "niche_id": str(row[2]) if row[2] else None,
                    "avg_views": float(row[4]),
                    "avg_engagement": float(row[5]),
                    "avg_clicks": float(row[6]),
                    "post_count": row[3],
                    "action": "suppress_loser",
                },
                status=OptimizationRecommendationStatus.PENDING.value,
            )
            recommendations.append(rec)

    return recommendations


async def _detect_trend_drift(
    session: AsyncSession, run_id: uuid.UUID
) -> list[OptimizationRecommendation]:
    recent_cutoff = datetime.now(timezone.utc) - timedelta(days=TREND_DRIFT_DAYS)
    older_cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    recent_stmt = (
        select(
            Niche.id,
            Niche.name,
            func.count(TrendItem.id).label("recent_trend_count"),
        )
        .join(TrendItem, TrendItem.niche_id == Niche.id)
        .where(TrendItem.discovered_at >= recent_cutoff)
        .group_by(Niche.id, Niche.name)
    )

    older_stmt = (
        select(
            Niche.id,
            func.count(TrendItem.id).label("older_trend_count"),
        )
        .join(TrendItem, TrendItem.niche_id == Niche.id)
        .where(TrendItem.discovered_at >= older_cutoff)
        .where(TrendItem.discovered_at < recent_cutoff)
        .group_by(Niche.id)
    )

    recent_result = await session.execute(recent_stmt)
    recent_rows = {str(r[0]): {"name": r[1], "count": r[2]} for r in recent_result.all()}

    older_result = await session.execute(older_stmt)
    older_rows = {str(r[0]): r[1] for r in older_result.all()}

    recommendations = []
    for niche_id, recent_data in recent_rows.items():
        older_count = older_rows.get(niche_id, 0)
        recent_count = recent_data["count"]

        if older_count > 0:
            weekly_rate = older_count / max(1, (LOOKBACK_DAYS - TREND_DRIFT_DAYS) / 7)
            recent_rate = recent_count / max(1, TREND_DRIFT_DAYS / 7)

            if weekly_rate > 0 and recent_rate < weekly_rate * 0.5:
                drift_pct = (1 - recent_rate / weekly_rate) * 100

                rec = OptimizationRecommendation(
                    id=uuid.uuid4(),
                    run_id=run_id,
                    recommendation_type=OptimizationRecommendationType.TREND_DRIFT.value,
                    entity_type="niche",
                    entity_id=niche_id,
                    title=f"Trend drift detected: {recent_data['name']}",
                    description=(
                        f"Trend volume for {recent_data['name']} dropped {drift_pct:.0f}% "
                        f"in the last {TREND_DRIFT_DAYS} days compared to the prior period. "
                        f"Recent: {recent_count} trends, Prior weekly avg: {weekly_rate:.1f}."
                    ),
                    priority=min(100, int(drift_pct)),
                    score=drift_pct,
                    action_data={
                        "niche_id": niche_id,
                        "niche_name": recent_data["name"],
                        "recent_count": recent_count,
                        "older_count": older_count,
                        "drift_pct": round(drift_pct, 1),
                        "action": "trend_drift",
                    },
                    status=OptimizationRecommendationStatus.PENDING.value,
                )
                recommendations.append(rec)

    return recommendations


async def _detect_saturation(
    session: AsyncSession, run_id: uuid.UUID
) -> list[OptimizationRecommendation]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=TREND_DRIFT_DAYS)

    stmt = (
        select(
            Niche.id,
            Niche.name,
            Account.id,
            Account.username,
            func.count(Post.id).label("post_count"),
        )
        .join(ContentPackage, ContentPackage.niche_id == Niche.id)
        .join(Post, Post.content_package_id == ContentPackage.id)
        .join(Account, Account.id == Post.account_id)
        .where(Post.posted_at >= cutoff)
        .group_by(Niche.id, Niche.name, Account.id, Account.username)
        .having(func.count(Post.id) >= SATURATION_THRESHOLD)
        .order_by(desc("post_count"))
    )

    result = await session.execute(stmt)
    rows = result.all()

    recommendations = []
    for row in rows:
        rec = OptimizationRecommendation(
            id=uuid.uuid4(),
            run_id=run_id,
            recommendation_type=OptimizationRecommendationType.SATURATION_WARNING.value,
            entity_type="account",
            entity_id=str(row[2]),
            title=f"Saturation warning: @{row[3]} in {row[1]}",
            description=(
                f"Account @{row[3]} has {row[4]} posts in niche '{row[1]}' "
                f"in the last {TREND_DRIFT_DAYS} days. This exceeds the saturation "
                f"threshold of {SATURATION_THRESHOLD}. Consider diversifying content "
                f"or reducing post frequency."
            ),
            priority=min(100, int(row[4] / SATURATION_THRESHOLD * 50)),
            score=float(row[4]),
            action_data={
                "niche_id": str(row[0]),
                "niche_name": row[1],
                "account_id": str(row[2]),
                "account_username": row[3],
                "post_count": row[4],
                "threshold": SATURATION_THRESHOLD,
                "action": "saturation_warning",
            },
            status=OptimizationRecommendationStatus.PENDING.value,
        )
        recommendations.append(rec)

    return recommendations


async def _generate_redistribution_recs(
    session: AsyncSession, run_id: uuid.UUID
) -> list[OptimizationRecommendation]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    stmt = (
        select(
            Account.id,
            Account.username,
            Account.operating_mode,
            Account.health_score,
            func.count(Post.id).label("post_count"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
        )
        .join(Post, Post.account_id == Account.id)
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .where(Post.posted_at >= cutoff)
        .where(Account.is_active == True)
        .group_by(Account.id, Account.username, Account.operating_mode, Account.health_score)
        .having(func.count(Post.id) >= 2)
    )

    result = await session.execute(stmt)
    rows = result.all()

    recommendations = []
    for row in rows:
        health = float(row[3]) if row[3] is not None else 50.0
        engagement = float(row[5])

        if health < 40 and engagement < 1.0:
            rec = OptimizationRecommendation(
                id=uuid.uuid4(),
                run_id=run_id,
                recommendation_type=OptimizationRecommendationType.REDISTRIBUTE.value,
                entity_type="account",
                entity_id=str(row[0]),
                title=f"Redistribute from @{row[1]}",
                description=(
                    f"Account @{row[1]} has low health ({health:.0f}) and low engagement "
                    f"({engagement:.2f}%). Consider redistributing content to healthier accounts."
                ),
                priority=max(1, int(100 - health)),
                score=100 - health,
                action_data={
                    "account_id": str(row[0]),
                    "account_username": row[1],
                    "operating_mode": row[2],
                    "health_score": health,
                    "avg_engagement": engagement,
                    "post_count": row[4],
                    "action": "redistribute",
                },
                status=OptimizationRecommendationStatus.PENDING.value,
            )
            recommendations.append(rec)

    return recommendations


async def get_optimization_runs(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[OptimizationRun], int]:
    count_stmt = select(func.count(OptimizationRun.id))
    total = (await session.execute(count_stmt)).scalar() or 0

    data_stmt = (
        select(OptimizationRun)
        .order_by(desc(OptimizationRun.started_at))
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await session.execute(data_stmt)
    return result.scalars().all(), total


async def get_optimization_run_by_id(
    session: AsyncSession, run_id: uuid.UUID
) -> OptimizationRun | None:
    stmt = select(OptimizationRun).where(OptimizationRun.id == run_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_recommendations(
    session: AsyncSession,
    run_id: uuid.UUID | None = None,
    recommendation_type: str | None = None,
    status: str | None = None,
    page: int = 1,
    per_page: int = 50,
) -> tuple[list[OptimizationRecommendation], int]:
    count_stmt = select(func.count(OptimizationRecommendation.id))
    data_stmt = select(OptimizationRecommendation).order_by(
        desc(OptimizationRecommendation.priority),
        desc(OptimizationRecommendation.score),
    )

    if run_id is not None:
        count_stmt = count_stmt.where(OptimizationRecommendation.run_id == run_id)
        data_stmt = data_stmt.where(OptimizationRecommendation.run_id == run_id)
    if recommendation_type:
        count_stmt = count_stmt.where(
            OptimizationRecommendation.recommendation_type == recommendation_type
        )
        data_stmt = data_stmt.where(
            OptimizationRecommendation.recommendation_type == recommendation_type
        )
    if status:
        count_stmt = count_stmt.where(OptimizationRecommendation.status == status)
        data_stmt = data_stmt.where(OptimizationRecommendation.status == status)

    total = (await session.execute(count_stmt)).scalar() or 0
    data_stmt = data_stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(data_stmt)
    return result.scalars().all(), total


async def update_recommendation_status(
    session: AsyncSession,
    recommendation_id: uuid.UUID,
    status: str,
    resolved_by_id: uuid.UUID | None = None,
) -> OptimizationRecommendation | None:
    stmt = select(OptimizationRecommendation).where(
        OptimizationRecommendation.id == recommendation_id
    )
    result = await session.execute(stmt)
    rec = result.scalar_one_or_none()
    if rec is None:
        return None

    rec.status = status
    if status in (
        OptimizationRecommendationStatus.ACCEPTED.value,
        OptimizationRecommendationStatus.REJECTED.value,
        OptimizationRecommendationStatus.IMPLEMENTED.value,
    ):
        rec.resolved_at = datetime.now(timezone.utc)
        rec.resolved_by_id = resolved_by_id

    await session.commit()
    await session.refresh(rec)
    return rec


async def get_latest_rankings(session: AsyncSession) -> dict:
    stmt = (
        select(OptimizationRun)
        .where(OptimizationRun.status == OptimizationRunStatus.COMPLETED.value)
        .order_by(desc(OptimizationRun.started_at))
        .limit(1)
    )
    result = await session.execute(stmt)
    latest = result.scalar_one_or_none()

    if latest is None:
        return {
            "last_run": None,
            "rankings": {
                "hooks": [],
                "cta_styles": [],
                "templates": [],
                "niches": [],
                "accounts": [],
                "platforms": [],
            },
        }

    rankings = latest.metrics.get("rankings", {})
    return {
        "last_run": {
            "id": str(latest.id),
            "run_type": latest.run_type,
            "started_at": latest.started_at.isoformat(),
            "completed_at": latest.completed_at.isoformat() if latest.completed_at else None,
            "recommendations_count": latest.recommendations_count,
        },
        "rankings": rankings,
    }


async def implement_clone_winner(
    session: AsyncSession,
    recommendation_id: uuid.UUID,
    current_user_id: uuid.UUID,
) -> dict:
    stmt = select(OptimizationRecommendation).where(
        OptimizationRecommendation.id == recommendation_id
    )
    result = await session.execute(stmt)
    rec = result.scalar_one_or_none()
    if rec is None:
        raise ValueError("Recommendation not found")
    if rec.recommendation_type != OptimizationRecommendationType.CLONE_WINNER.value:
        raise ValueError("Recommendation is not a clone_winner type")

    content_package_id = rec.action_data.get("content_package_id")
    if not content_package_id:
        raise ValueError("No content_package_id in recommendation action_data")

    from app.services.content_generation import clone_winner_content_package

    clone, variants = await clone_winner_content_package(
        session,
        source_package_id=uuid.UUID(content_package_id),
        current_user=type("User", (), {"id": current_user_id})(),
    )

    rec.status = OptimizationRecommendationStatus.IMPLEMENTED.value
    rec.resolved_at = datetime.now(timezone.utc)
    rec.resolved_by_id = current_user_id
    await session.commit()

    return {
        "recommendation_id": str(recommendation_id),
        "cloned_package_id": str(clone.id),
        "variant_count": len(variants),
        "status": "implemented",
    }

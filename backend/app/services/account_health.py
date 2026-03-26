import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.account_health_event import AccountHealthEvent
from app.models.click_event import ClickEvent
from app.models.content_package import ContentPackage
from app.models.post import Post
from app.models.post_metric import PostMetric
from app.models.publish_job import PublishJob


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _to_percent(value: float) -> float:
    return round(_clamp01(value) * 100.0, 2)


def _mode_for_score(score: float) -> str:
    if score >= 72:
        return "normal"
    if score >= 50:
        return "cautious"
    if score >= 30:
        return "recovery"
    return "paused"


async def _posting_consistency_factor(session: AsyncSession, account_id: uuid.UUID, now: datetime) -> float:
    since = now - timedelta(days=14)
    count = (
        await session.execute(
            select(func.count(Post.id)).where(Post.account_id == account_id, Post.posted_at >= since)
        )
    ).scalar() or 0
    target = 14  # baseline: one post/day
    return _clamp01(count / target)


async def _overposting_risk_factor(session: AsyncSession, account_id: uuid.UUID, now: datetime) -> float:
    since = now - timedelta(days=7)
    rows = (
        await session.execute(
            select(
                func.date_trunc("day", Post.posted_at).label("day"),
                func.count(Post.id).label("count"),
            )
            .where(Post.account_id == account_id, Post.posted_at >= since)
            .group_by("day")
        )
    ).all()
    if not rows:
        return 1.0
    worst = max(int(r.count or 0) for r in rows)
    if worst <= 3:
        return 1.0
    if worst >= 8:
        return 0.0
    return _clamp01(1.0 - ((worst - 3) / 5))


async def _duplicate_content_risk_factor(session: AsyncSession, account_id: uuid.UUID) -> float:
    stmt = (
        select(func.avg(ContentPackage.similarity_score))
        .join(Post, Post.content_package_id == ContentPackage.id)
        .where(Post.account_id == account_id)
    )
    avg_sim = (await session.execute(stmt)).scalar()
    if avg_sim is None:
        return 1.0
    return _clamp01(1.0 - float(avg_sim))


async def _retention_trend_factor(session: AsyncSession, account_id: uuid.UUID, now: datetime) -> float:
    recent_since = now - timedelta(days=7)
    prior_since = now - timedelta(days=14)

    recent_stmt = (
        select(func.avg(PostMetric.watch_time_seconds))
        .join(Post, Post.id == PostMetric.post_id)
        .where(Post.account_id == account_id, PostMetric.collected_at >= recent_since)
    )
    prior_stmt = (
        select(func.avg(PostMetric.watch_time_seconds))
        .join(Post, Post.id == PostMetric.post_id)
        .where(
            Post.account_id == account_id,
            PostMetric.collected_at >= prior_since,
            PostMetric.collected_at < recent_since,
        )
    )
    recent = (await session.execute(recent_stmt)).scalar()
    prior = (await session.execute(prior_stmt)).scalar()
    if recent is None and prior is None:
        return 0.6
    if prior is None or prior == 0:
        return _clamp01((float(recent or 0) / 120.0))
    delta = (float(recent or 0) - float(prior)) / float(prior)
    return _clamp01(0.5 + (delta * 0.5))


async def _engagement_quality_factor(session: AsyncSession, account_id: uuid.UUID, now: datetime) -> float:
    since = now - timedelta(days=14)
    stmt = (
        select(
            func.avg(PostMetric.engagement_rate),
            func.avg(
                case(
                    (
                        PostMetric.views > 0,
                        ((PostMetric.comments + PostMetric.shares) * 1.0) / PostMetric.views,
                    ),
                    else_=0.0,
                )
            ),
        )
        .join(Post, Post.id == PostMetric.post_id)
        .where(Post.account_id == account_id, PostMetric.collected_at >= since)
    )
    row = (await session.execute(stmt)).one()
    engagement = float(row[0] or 0.0)
    quality_signal = float(row[1] or 0.0)
    engagement_norm = _clamp01(engagement / 0.12)  # 12% considered strong
    quality_norm = _clamp01(quality_signal / 0.05)  # 5% comments+shares/views strong
    return _clamp01((engagement_norm * 0.7) + (quality_norm * 0.3))


async def _warnings_flags_factor(session: AsyncSession, account_id: uuid.UUID) -> float:
    stmt = select(func.count(PublishJob.id)).where(
        PublishJob.account_id == account_id, PublishJob.status == "failed"
    )
    failed = int((await session.execute(stmt)).scalar() or 0)
    if failed == 0:
        return 1.0
    if failed >= 10:
        return 0.0
    return _clamp01(1.0 - (failed / 10))


async def _outbound_link_aggression_factor(
    session: AsyncSession, account_id: uuid.UUID, now: datetime
) -> float:
    since = now - timedelta(days=14)
    post_count = (
        await session.execute(
            select(func.count(Post.id)).where(Post.account_id == account_id, Post.posted_at >= since)
        )
    ).scalar() or 0
    click_count = (
        await session.execute(
            select(func.count(ClickEvent.id))
            .join(Post, Post.id == ClickEvent.post_id)
            .where(Post.account_id == account_id, ClickEvent.clicked_at >= since)
        )
    ).scalar() or 0
    if post_count == 0:
        return 1.0
    click_per_post = float(click_count) / float(post_count)
    # Too aggressive if clicks/post is very high vs baseline in this simplistic model.
    if click_per_post <= 15:
        return 1.0
    if click_per_post >= 80:
        return 0.0
    return _clamp01(1.0 - ((click_per_post - 15) / 65))


async def _recommendation_decline_factor(session: AsyncSession, account_id: uuid.UUID) -> float:
    stmt = (
        select(func.avg(ContentPackage.risk_score))
        .join(Post, Post.content_package_id == ContentPackage.id)
        .where(Post.account_id == account_id)
    )
    avg_risk = (await session.execute(stmt)).scalar()
    if avg_risk is None:
        return 0.8
    return _clamp01(1.0 - float(avg_risk))


async def _low_quality_post_ratio_factor(session: AsyncSession, account_id: uuid.UUID, now: datetime) -> float:
    since = now - timedelta(days=14)
    totals = (
        await session.execute(
            select(
                func.count(PostMetric.id),
                func.count(
                    case(
                        (PostMetric.engagement_rate < 0.01, 1),
                    )
                ),
            )
            .join(Post, Post.id == PostMetric.post_id)
            .where(Post.account_id == account_id, PostMetric.collected_at >= since)
        )
    ).one()
    total = int(totals[0] or 0)
    low = int(totals[1] or 0)
    if total == 0:
        return 0.8
    low_ratio = low / total
    return _clamp01(1.0 - low_ratio)


async def calculate_account_health(session: AsyncSession, account: Account) -> dict:
    now = datetime.now(timezone.utc)
    factors = {
        "posting_consistency": await _posting_consistency_factor(session, account.id, now),
        "overposting_risk": await _overposting_risk_factor(session, account.id, now),
        "duplicate_content_risk": await _duplicate_content_risk_factor(session, account.id),
        "retention_trend": await _retention_trend_factor(session, account.id, now),
        "engagement_quality": await _engagement_quality_factor(session, account.id, now),
        "warnings_flags": await _warnings_flags_factor(session, account.id),
        "outbound_link_aggression": await _outbound_link_aggression_factor(session, account.id, now),
        "recommendation_decline": await _recommendation_decline_factor(session, account.id),
        "low_quality_post_ratio": await _low_quality_post_ratio_factor(session, account.id, now),
    }

    weights = {
        "posting_consistency": 0.12,
        "overposting_risk": 0.1,
        "duplicate_content_risk": 0.12,
        "retention_trend": 0.14,
        "engagement_quality": 0.16,
        "warnings_flags": 0.1,
        "outbound_link_aggression": 0.08,
        "recommendation_decline": 0.08,
        "low_quality_post_ratio": 0.1,
    }
    weighted = sum(factors[name] * weights[name] for name in factors.keys())
    score = _to_percent(weighted)
    mode = _mode_for_score(score)

    factor_percentages = {name: _to_percent(value) for name, value in factors.items()}
    return {"health_score": score, "operating_mode": mode, "factors": factor_percentages}


def _build_suggestions(payload: dict) -> list[str]:
    factors: dict = payload["factors"]
    suggestions: list[str] = []
    if factors["posting_consistency"] < 50:
        suggestions.append("Increase posting consistency with a minimum 1 post/day warmup cadence.")
    if factors["overposting_risk"] < 60:
        suggestions.append("Reduce daily post volume and enforce cooldown windows to avoid overposting.")
    if factors["duplicate_content_risk"] < 65:
        suggestions.append("Diversify hooks/scripts and avoid repeating high-similarity content packages.")
    if factors["retention_trend"] < 55:
        suggestions.append("Shorten intros and tighten first 3 seconds to improve watch-time retention.")
    if factors["engagement_quality"] < 55:
        suggestions.append("Prioritize high-conversation formats and ask direct engagement prompts.")
    if factors["warnings_flags"] < 70:
        suggestions.append("Review failed publish jobs and resolve platform warnings before scaling.")
    if factors["outbound_link_aggression"] < 60:
        suggestions.append("Lower outbound CTA frequency and rebalance non-link content.")
    if factors["recommendation_decline"] < 60:
        suggestions.append("Lower risk-profile claims to reduce recommendation suppression likelihood.")
    if factors["low_quality_post_ratio"] < 60:
        suggestions.append("Suppress low-performing templates and recycle only top-decile variants.")
    return suggestions[:6]


async def persist_account_health(session: AsyncSession, account: Account) -> AccountHealthEvent:
    payload = await calculate_account_health(session, account)
    account.health_score = payload["health_score"]
    account.operating_mode = payload["operating_mode"]
    notes = "; ".join(_build_suggestions(payload)) or None
    event = AccountHealthEvent(
        account_id=account.id,
        health_score=payload["health_score"],
        operating_mode=payload["operating_mode"],
        factors=payload["factors"],
        notes=notes,
    )
    session.add(event)
    await session.commit()
    await session.refresh(event)
    return event


async def recalculate_account_health(
    session: AsyncSession, account_id: uuid.UUID | None = None
) -> list[AccountHealthEvent]:
    if account_id:
        account = (
            await session.execute(select(Account).where(Account.id == account_id))
        ).scalar_one_or_none()
        if account is None:
            raise ValueError("Account not found")
        return [await persist_account_health(session, account)]

    accounts = (await session.execute(select(Account).where(Account.is_active == True))).scalars().all()  # noqa: E712
    events = []
    for account in accounts:
        event = await persist_account_health(session, account)
        events.append(event)
    return events


async def health_timeline(
    session: AsyncSession,
    *,
    account_id: uuid.UUID,
    limit: int = 30,
) -> list[AccountHealthEvent]:
    stmt = (
        select(AccountHealthEvent)
        .where(AccountHealthEvent.account_id == account_id)
        .order_by(desc(AccountHealthEvent.created_at))
        .limit(limit)
    )
    return (await session.execute(stmt)).scalars().all()


async def health_heatmap(session: AsyncSession) -> list[dict]:
    accounts = (
        await session.execute(
            select(
                Account.id,
                Account.username,
                Account.stage,
                Account.operating_mode,
                Account.health_score,
                Account.platform_id,
                Account.niche_id,
            )
            .where(Account.is_active == True)  # noqa: E712
            .order_by(Account.health_score.asc().nullslast())
        )
    ).all()
    return [
        {
            "account_id": str(a.id),
            "username": a.username,
            "stage": a.stage,
            "operating_mode": a.operating_mode,
            "health_score": float(a.health_score or 0.0),
            "platform_id": str(a.platform_id) if a.platform_id else None,
            "niche_id": str(a.niche_id) if a.niche_id else None,
            "severity": (
                "critical"
                if float(a.health_score or 0) < 30
                else "warning"
                if float(a.health_score or 0) < 50
                else "healthy"
            ),
        }
        for a in accounts
    ]


async def redistribution_suggestions(session: AsyncSession) -> list[dict]:
    accounts = (
        await session.execute(
            select(Account.id, Account.username, Account.health_score, Account.stage, Account.operating_mode)
            .where(Account.is_active == True)  # noqa: E712
        )
    ).all()
    weak = [a for a in accounts if float(a.health_score or 0) < 45]
    strong = [a for a in accounts if float(a.health_score or 0) >= 70]
    suggestions = []
    for idx, low in enumerate(weak):
        if not strong:
            break
        high = strong[idx % len(strong)]
        suggestions.append(
            {
                "from_account_id": str(low.id),
                "from_username": low.username,
                "to_account_id": str(high.id),
                "to_username": high.username,
                "reason": "Redistribute higher-risk content away from low-health account",
                "priority": "high" if float(low.health_score or 0) < 30 else "medium",
            }
        )
    return suggestions[:15]

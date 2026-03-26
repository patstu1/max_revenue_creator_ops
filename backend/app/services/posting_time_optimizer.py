import uuid
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import delete, desc, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.click_event import ClickEvent
from app.models.platform import Platform
from app.models.post import Post
from app.models.post_metric import PostMetric
from app.models.posting_schedule import OptimalPostingWindow, PostingTimeAnalysis
from app.models.revenue_event import RevenueEvent

logger = structlog.get_logger()

LOOKBACK_DAYS = 60
MIN_SAMPLES_PER_SLOT = 2


async def analyze_posting_times(
    session: AsyncSession,
    account_id: uuid.UUID | None = None,
) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    accounts_stmt = select(Account).where(Account.is_active == True)
    if account_id:
        accounts_stmt = accounts_stmt.where(Account.id == account_id)

    accounts = (await session.execute(accounts_stmt)).scalars().all()
    results = []

    for account in accounts:
        try:
            analysis = await _analyze_account(session, account, cutoff)
            results.append({
                "account_id": str(account.id),
                "username": account.username,
                "platform_id": str(account.platform_id),
                "slots_analyzed": analysis["slots_analyzed"],
                "windows_created": analysis["windows_created"],
            })
        except Exception as e:
            logger.error(
                "posting_time_analysis_error",
                account_id=str(account.id),
                error=str(e),
            )
            results.append({
                "account_id": str(account.id),
                "username": account.username,
                "error": str(e),
            })

    return results


async def _analyze_account(
    session: AsyncSession,
    account: Account,
    cutoff: datetime,
) -> dict:
    stmt = (
        select(
            extract("dow", Post.posted_at).label("day_of_week"),
            extract("hour", Post.posted_at).label("hour_utc"),
            func.count(Post.id).label("sample_size"),
            func.coalesce(func.avg(PostMetric.views), 0).label("avg_views"),
            func.coalesce(func.avg(PostMetric.engagement_rate), 0).label("avg_engagement"),
            func.coalesce(func.avg(PostMetric.click_count), 0).label("avg_clicks"),
        )
        .outerjoin(PostMetric, PostMetric.post_id == Post.id)
        .where(Post.account_id == account.id)
        .where(Post.posted_at >= cutoff)
        .group_by("day_of_week", "hour_utc")
        .having(func.count(Post.id) >= MIN_SAMPLES_PER_SLOT)
    )

    result = await session.execute(stmt)
    rows = result.all()

    revenue_stmt = (
        select(
            extract("dow", Post.posted_at).label("day_of_week"),
            extract("hour", Post.posted_at).label("hour_utc"),
            func.coalesce(func.avg(RevenueEvent.amount), 0).label("avg_revenue"),
        )
        .outerjoin(RevenueEvent, RevenueEvent.post_id == Post.id)
        .where(Post.account_id == account.id)
        .where(Post.posted_at >= cutoff)
        .group_by("day_of_week", "hour_utc")
    )
    revenue_result = await session.execute(revenue_stmt)
    revenue_map = {
        (int(r[0]), int(r[1])): float(r[2]) for r in revenue_result.all()
    }

    await session.execute(
        delete(PostingTimeAnalysis).where(
            PostingTimeAnalysis.account_id == account.id,
            PostingTimeAnalysis.platform_id == account.platform_id,
        )
    )

    analyses = []
    for row in rows:
        dow = int(row[0])
        hour = int(row[1])
        avg_views = float(row[3])
        avg_engagement = float(row[4])
        avg_clicks = float(row[5])
        avg_revenue = revenue_map.get((dow, hour), 0.0)

        composite = (
            avg_views * 0.3
            + avg_engagement * 20.0
            + avg_clicks * 5.0
            + avg_revenue * 2.0
        )

        analysis = PostingTimeAnalysis(
            id=uuid.uuid4(),
            account_id=account.id,
            platform_id=account.platform_id,
            day_of_week=dow,
            hour_utc=hour,
            sample_size=row[2],
            avg_views=avg_views,
            avg_engagement_rate=avg_engagement,
            avg_clicks=avg_clicks,
            avg_revenue=avg_revenue,
            composite_score=composite,
        )
        session.add(analysis)
        analyses.append(analysis)

    await session.execute(
        delete(OptimalPostingWindow).where(
            OptimalPostingWindow.account_id == account.id,
            OptimalPostingWindow.platform_id == account.platform_id,
        )
    )

    windows_created = 0
    for dow in range(7):
        day_slots = [a for a in analyses if a.day_of_week == dow]
        if not day_slots:
            continue

        day_slots.sort(key=lambda x: x.composite_score, reverse=True)
        best = day_slots[0]
        fallback = day_slots[1] if len(day_slots) > 1 else day_slots[0]

        max_score = max(a.composite_score for a in analyses) if analyses else 1
        confidence = best.composite_score / max(1, max_score)

        window = OptimalPostingWindow(
            id=uuid.uuid4(),
            account_id=account.id,
            platform_id=account.platform_id,
            day_of_week=dow,
            optimal_hour_utc=best.hour_utc,
            fallback_hour_utc=fallback.hour_utc,
            confidence=min(1.0, confidence),
            expected_views=best.avg_views,
            expected_engagement=best.avg_engagement_rate,
            is_active=True,
        )
        session.add(window)
        windows_created += 1

    await session.commit()

    return {
        "slots_analyzed": len(analyses),
        "windows_created": windows_created,
    }


async def get_optimal_windows(
    session: AsyncSession,
    account_id: uuid.UUID,
) -> list[OptimalPostingWindow]:
    stmt = (
        select(OptimalPostingWindow)
        .where(OptimalPostingWindow.account_id == account_id)
        .where(OptimalPostingWindow.is_active == True)
        .order_by(OptimalPostingWindow.day_of_week)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_posting_heatmap(
    session: AsyncSession,
    account_id: uuid.UUID,
) -> list[PostingTimeAnalysis]:
    stmt = (
        select(PostingTimeAnalysis)
        .where(PostingTimeAnalysis.account_id == account_id)
        .order_by(PostingTimeAnalysis.day_of_week, PostingTimeAnalysis.hour_utc)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_next_optimal_slot(
    session: AsyncSession,
    account_id: uuid.UUID,
) -> dict | None:
    now = datetime.now(timezone.utc)
    current_dow = now.weekday()
    current_hour = now.hour

    dow_map = {
        0: 1,
        1: 2,
        2: 3,
        3: 4,
        4: 5,
        5: 6,
        6: 0,
    }
    pg_dow = dow_map[current_dow]

    stmt = (
        select(OptimalPostingWindow)
        .where(OptimalPostingWindow.account_id == account_id)
        .where(OptimalPostingWindow.is_active == True)
        .order_by(OptimalPostingWindow.day_of_week, OptimalPostingWindow.optimal_hour_utc)
    )
    result = await session.execute(stmt)
    windows = result.scalars().all()

    if not windows:
        return None

    for window in windows:
        if window.day_of_week > pg_dow or (
            window.day_of_week == pg_dow and window.optimal_hour_utc > current_hour
        ):
            return {
                "day_of_week": window.day_of_week,
                "hour_utc": window.optimal_hour_utc,
                "confidence": window.confidence,
                "expected_views": window.expected_views,
                "expected_engagement": window.expected_engagement,
            }

    first = windows[0]
    return {
        "day_of_week": first.day_of_week,
        "hour_utc": first.optimal_hour_utc,
        "confidence": first.confidence,
        "expected_views": first.expected_views,
        "expected_engagement": first.expected_engagement,
    }


async def get_posting_schedule_summary(session: AsyncSession) -> dict:
    accounts_stmt = select(func.count(func.distinct(OptimalPostingWindow.account_id)))
    accounts_count = (await session.execute(accounts_stmt)).scalar() or 0

    windows_stmt = select(func.count(OptimalPostingWindow.id))
    windows_count = (await session.execute(windows_stmt)).scalar() or 0

    last_stmt = (
        select(PostingTimeAnalysis.analyzed_at)
        .order_by(desc(PostingTimeAnalysis.analyzed_at))
        .limit(1)
    )
    last = (await session.execute(last_stmt)).scalar_one_or_none()

    return {
        "accounts_analyzed": accounts_count,
        "total_windows": windows_count,
        "last_analysis_at": last.isoformat() if last else None,
    }

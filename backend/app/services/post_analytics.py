import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.content_package import ContentPackage
from app.models.content_variant import ContentVariant
from app.models.niche import Niche
from app.models.offer import Offer
from app.models.platform import Platform
from app.models.post import Post
from app.models.post_metric import PostMetric
from app.models.publish_job import PublishJob
from app.models.revenue_event import RevenueEvent


async def list_posts(
    session: AsyncSession,
    *,
    page: int,
    per_page: int,
    account_id: uuid.UUID | None,
    platform_id: uuid.UUID | None,
    status: str | None,
) -> tuple[list[Post], int]:
    count_stmt = select(func.count(Post.id))
    data_stmt = select(Post).order_by(desc(Post.posted_at))
    if account_id:
        count_stmt = count_stmt.where(Post.account_id == account_id)
        data_stmt = data_stmt.where(Post.account_id == account_id)
    if platform_id:
        count_stmt = count_stmt.where(Post.platform_id == platform_id)
        data_stmt = data_stmt.where(Post.platform_id == platform_id)
    if status:
        count_stmt = count_stmt.where(Post.status == status)
        data_stmt = data_stmt.where(Post.status == status)
    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


async def create_post(session: AsyncSession, payload: dict) -> Post:
    post = Post(**payload, extra_data=payload.get("extra_data") or {})
    session.add(post)
    await session.commit()
    await session.refresh(post)
    return post


async def get_post(session: AsyncSession, post_id: uuid.UUID) -> Post | None:
    return (await session.execute(select(Post).where(Post.id == post_id))).scalar_one_or_none()


async def update_post(session: AsyncSession, post_id: uuid.UUID, payload: dict) -> Post | None:
    post = await get_post(session, post_id)
    if post is None:
        return None
    for key, value in payload.items():
        setattr(post, key, value)
    await session.commit()
    await session.refresh(post)
    return post


async def list_post_metrics(
    session: AsyncSession,
    *,
    page: int,
    per_page: int,
    post_id: uuid.UUID | None,
) -> tuple[list[PostMetric], int]:
    count_stmt = select(func.count(PostMetric.id))
    data_stmt = select(PostMetric).order_by(desc(PostMetric.collected_at))
    if post_id:
        count_stmt = count_stmt.where(PostMetric.post_id == post_id)
        data_stmt = data_stmt.where(PostMetric.post_id == post_id)
    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


async def ingest_post_metric(session: AsyncSession, payload: dict) -> PostMetric:
    metric = PostMetric(**payload)
    session.add(metric)
    await session.commit()
    await session.refresh(metric)
    return metric


async def _summary_cards(session: AsyncSession, start: datetime, end: datetime) -> dict:
    now = datetime.now(timezone.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    posts_today = (
        await session.execute(select(func.count(Post.id)).where(Post.posted_at >= day_start))
    ).scalar() or 0
    posts_mtd = (
        await session.execute(select(func.count(Post.id)).where(Post.posted_at >= month_start))
    ).scalar() or 0
    revenue_today = (
        await session.execute(
            select(func.coalesce(func.sum(RevenueEvent.amount), 0)).where(
                RevenueEvent.recorded_at >= day_start
            )
        )
    ).scalar() or 0
    revenue_mtd = (
        await session.execute(
            select(func.coalesce(func.sum(RevenueEvent.amount), 0)).where(
                RevenueEvent.recorded_at >= month_start
            )
        )
    ).scalar() or 0
    return {
        "posts_today": int(posts_today),
        "posts_mtd": int(posts_mtd),
        "revenue_today": float(revenue_today),
        "revenue_mtd": float(revenue_mtd),
    }


async def _top_platforms(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    rows = (
        await session.execute(
            select(
                Platform.id,
                Platform.name,
                func.count(Post.id).label("post_count"),
            )
            .join(Post, Post.platform_id == Platform.id)
            .where(Post.posted_at >= start, Post.posted_at <= end)
            .group_by(Platform.id, Platform.name)
            .order_by(desc("post_count"))
            .limit(10)
        )
    ).all()
    return [{"id": str(r.id), "name": r.name, "value": float(r.post_count)} for r in rows]


async def _top_niches(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    rows = (
        await session.execute(
            select(
                Niche.id,
                Niche.name,
                func.count(Post.id).label("post_count"),
            )
            .join(Account, Account.niche_id == Niche.id)
            .join(Post, Post.account_id == Account.id)
            .where(Post.posted_at >= start, Post.posted_at <= end)
            .group_by(Niche.id, Niche.name)
            .order_by(desc("post_count"))
            .limit(10)
        )
    ).all()
    return [{"id": str(r.id), "name": r.name, "value": float(r.post_count)} for r in rows]


async def _top_accounts(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    rows = (
        await session.execute(
            select(
                Account.id,
                Account.username,
                func.count(Post.id).label("post_count"),
                func.coalesce(func.sum(RevenueEvent.amount), 0).label("revenue"),
            )
            .join(Post, Post.account_id == Account.id)
            .outerjoin(RevenueEvent, RevenueEvent.post_id == Post.id)
            .where(Post.posted_at >= start, Post.posted_at <= end)
            .group_by(Account.id, Account.username)
            .order_by(desc("revenue"), desc("post_count"))
            .limit(10)
        )
    ).all()
    return [
        {"id": str(r.id), "name": r.username, "value": float(r.revenue), "secondary": float(r.post_count)}
        for r in rows
    ]


async def _hook_performance(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    rows = (
        await session.execute(
            select(
                ContentPackage.hook,
                func.avg(PostMetric.engagement_rate).label("eng"),
            )
            .join(Post, Post.content_package_id == ContentPackage.id)
            .join(PostMetric, PostMetric.post_id == Post.id)
            .where(PostMetric.collected_at >= start, PostMetric.collected_at <= end)
            .group_by(ContentPackage.hook)
            .order_by(desc("eng"))
            .limit(10)
        )
    ).all()
    return [{"id": None, "name": (r.hook or "Unknown")[:120], "value": float(r.eng or 0)} for r in rows]


async def _cta_performance(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    rows = (
        await session.execute(
            select(
                ContentPackage.cta_text,
                func.coalesce(func.sum(RevenueEvent.amount), 0).label("revenue"),
                func.count(Post.id).label("posts"),
            )
            .join(Post, Post.content_package_id == ContentPackage.id)
            .outerjoin(RevenueEvent, RevenueEvent.post_id == Post.id)
            .where(Post.posted_at >= start, Post.posted_at <= end)
            .group_by(ContentPackage.cta_text)
            .order_by(desc("revenue"), desc("posts"))
            .limit(10)
        )
    ).all()
    return [
        {"id": None, "name": (r.cta_text or "No CTA")[:120], "value": float(r.revenue or 0), "secondary": float(r.posts)}
        for r in rows
    ]


async def _template_performance(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    rows = (
        await session.execute(
            select(
                ContentVariant.variant_type,
                func.avg(PostMetric.engagement_rate).label("eng"),
                func.count(Post.id).label("posts"),
            )
            .join(PublishJob, PublishJob.content_variant_id == ContentVariant.id)
            .join(Post, Post.publish_job_id == PublishJob.id)
            .join(PostMetric, PostMetric.post_id == Post.id)
            .where(PostMetric.collected_at >= start, PostMetric.collected_at <= end)
            .group_by(ContentVariant.variant_type)
            .order_by(desc("eng"), desc("posts"))
            .limit(10)
        )
    ).all()
    return [
        {"id": None, "name": r.variant_type or "unknown", "value": float(r.eng or 0), "secondary": float(r.posts)}
        for r in rows
    ]


async def _revenue_by_offer(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    rows = (
        await session.execute(
            select(
                Offer.id,
                Offer.name,
                func.coalesce(func.sum(RevenueEvent.amount), 0).label("rev"),
            )
            .join(RevenueEvent, RevenueEvent.offer_id == Offer.id)
            .where(RevenueEvent.recorded_at >= start, RevenueEvent.recorded_at <= end)
            .group_by(Offer.id, Offer.name)
            .order_by(desc("rev"))
            .limit(10)
        )
    ).all()
    return [{"id": str(r.id), "name": r.name, "value": float(r.rev)} for r in rows]


async def _revenue_by_account(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    rows = (
        await session.execute(
            select(
                Account.id,
                Account.username,
                func.coalesce(func.sum(RevenueEvent.amount), 0).label("rev"),
            )
            .join(RevenueEvent, RevenueEvent.account_id == Account.id)
            .where(RevenueEvent.recorded_at >= start, RevenueEvent.recorded_at <= end)
            .group_by(Account.id, Account.username)
            .order_by(desc("rev"))
            .limit(10)
        )
    ).all()
    return [{"id": str(r.id), "name": r.username, "value": float(r.rev)} for r in rows]


async def _revenue_by_platform(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    rows = (
        await session.execute(
            select(
                Platform.id,
                Platform.name,
                func.coalesce(func.sum(RevenueEvent.amount), 0).label("rev"),
            )
            .join(Post, Post.platform_id == Platform.id)
            .join(RevenueEvent, RevenueEvent.post_id == Post.id)
            .where(RevenueEvent.recorded_at >= start, RevenueEvent.recorded_at <= end)
            .group_by(Platform.id, Platform.name)
            .order_by(desc("rev"))
            .limit(10)
        )
    ).all()
    return [{"id": str(r.id), "name": r.name, "value": float(r.rev)} for r in rows]


async def _timeseries(session: AsyncSession, start: datetime, end: datetime) -> list[dict]:
    post_rows = (
        await session.execute(
            select(
                func.date_trunc("day", Post.posted_at).label("d"),
                func.count(Post.id).label("posts"),
            )
            .where(Post.posted_at >= start, Post.posted_at <= end)
            .group_by("d")
            .order_by("d")
        )
    ).all()
    rev_rows = (
        await session.execute(
            select(
                func.date_trunc("day", RevenueEvent.recorded_at).label("d"),
                func.coalesce(func.sum(RevenueEvent.amount), 0).label("rev"),
            )
            .where(RevenueEvent.recorded_at >= start, RevenueEvent.recorded_at <= end)
            .group_by("d")
            .order_by("d")
        )
    ).all()
    post_map = {r.d.date().isoformat(): int(r.posts or 0) for r in post_rows}
    rev_map = {r.d.date().isoformat(): float(r.rev or 0) for r in rev_rows}
    days = (end.date() - start.date()).days + 1
    points = []
    for idx in range(max(days, 0)):
        d = (start.date() + timedelta(days=idx)).isoformat()
        points.append({"date": d, "posts": post_map.get(d, 0), "revenue": rev_map.get(d, 0.0)})
    return points


async def analytics_summary(
    session: AsyncSession,
    *,
    start: datetime,
    end: datetime,
    include_comparison: bool = False,
) -> dict:
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    if end < start:
        raise ValueError("end_date must be >= start_date")

    summary = await _summary_cards(session, start, end)
    top_platforms = await _top_platforms(session, start, end)
    top_niches = await _top_niches(session, start, end)
    top_accounts = await _top_accounts(session, start, end)
    hook_performance = await _hook_performance(session, start, end)
    cta_performance = await _cta_performance(session, start, end)
    template_performance = await _template_performance(session, start, end)
    revenue_by_offer = await _revenue_by_offer(session, start, end)
    revenue_by_account = await _revenue_by_account(session, start, end)
    revenue_by_platform = await _revenue_by_platform(session, start, end)
    timeseries = await _timeseries(session, start, end)

    comparison_range = None
    summary_comparison = None
    if include_comparison:
        days = max((end.date() - start.date()).days + 1, 1)
        prev_end = start - timedelta(seconds=1)
        prev_start = prev_end - timedelta(days=days - 1)
        comparison_range = {"start_date": prev_start, "end_date": prev_end}
        summary_comparison = await _summary_cards(session, prev_start, prev_end)

    return {
        "range": {"start_date": start, "end_date": end},
        "comparison_range": comparison_range,
        "summary": summary,
        "summary_comparison": summary_comparison,
        "top_platforms": top_platforms,
        "top_niches": top_niches,
        "top_accounts": top_accounts,
        "hook_performance": hook_performance,
        "cta_performance": cta_performance,
        "template_performance": template_performance,
        "revenue_by_offer": revenue_by_offer,
        "revenue_by_account": revenue_by_account,
        "revenue_by_platform": revenue_by_platform,
        "timeseries": timeseries,
    }

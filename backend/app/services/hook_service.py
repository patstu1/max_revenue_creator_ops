import random
import re
import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.hook_template import HookPerformance, HookTemplate

logger = structlog.get_logger()

TIMING_SWAPS = [
    ("today", "recently"), ("today", "this morning"), ("today", "last night"),
    ("after 30", "after just 2 weeks"), ("after 30", "within days"),
    ("every day", "each morning"), ("every day", "nightly"),
    ("every night", "before bed"), ("every morning", "first thing"),
]

CONTEXT_SWAPS = [
    ("morning", "night"), ("night", "morning"), ("daily", "weekly"),
    ("routine", "protocol"), ("habit", "practice"),
]

INTENSITY_SWAPS = [
    ("no one tells you", "most people don't realize"),
    ("no one tells you", "doctors won't mention"),
    ("most people don't realize", "the truth is"),
    ("secret", "overlooked"), ("hidden", "surprising"),
    ("never", "rarely"), ("always", "almost always"),
    ("shocking", "eye-opening"), ("dangerous", "risky"),
]


async def get_hooks_by_niche(
    session: AsyncSession, niche: str, active_only: bool = True
) -> list[HookTemplate]:
    stmt = select(HookTemplate).where(HookTemplate.niche == niche)
    if active_only:
        stmt = stmt.where(HookTemplate.is_active == True)
    stmt = stmt.order_by(desc(HookTemplate.created_at))
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_random_hooks(
    session: AsyncSession, niche: str, limit: int = 5
) -> list[HookTemplate]:
    hooks = await get_hooks_by_niche(session, niche)
    if len(hooks) <= limit:
        return hooks
    return random.sample(hooks, limit)


async def rank_hooks_by_performance(
    session: AsyncSession, niche: str | None = None, limit: int = 20
) -> list[dict]:
    stmt = (
        select(HookTemplate, HookPerformance)
        .outerjoin(HookPerformance, HookPerformance.hook_id == HookTemplate.id)
        .where(HookTemplate.is_active == True)
    )
    if niche:
        stmt = stmt.where(HookTemplate.niche == niche)
    stmt = stmt.order_by(desc(func.coalesce(HookPerformance.score, 0))).limit(limit)

    result = await session.execute(stmt)
    rows = result.all()

    ranked = []
    for hook, perf in rows:
        ranked.append({
            "id": str(hook.id),
            "niche": hook.niche,
            "hook_text": hook.hook_text,
            "emotion_type": hook.emotion_type,
            "intent_level": hook.intent_level,
            "usage_count": hook.usage_count,
            "score": perf.score if perf else 0,
            "avg_views": perf.avg_views if perf else 0,
            "avg_retention": perf.avg_retention if perf else 0,
            "ctr": perf.ctr if perf else 0,
            "conversions": perf.conversions if perf else 0,
            "revenue": perf.revenue if perf else 0,
        })
    return ranked


def expand_hook_variations(hook_text: str, count: int = 10) -> list[str]:
    variations = set()
    variations.add(hook_text)

    all_swaps = TIMING_SWAPS + CONTEXT_SWAPS + INTENSITY_SWAPS

    for old, new in all_swaps:
        if old.lower() in hook_text.lower():
            variant = re.sub(re.escape(old), new, hook_text, flags=re.IGNORECASE)
            if variant != hook_text:
                variations.add(variant)

    prefixes = [
        "Stop everything — ", "You need to hear this — ",
        "Here's what changed everything — ", "I just found out — ",
        "Nobody is talking about this — ", "Wait — ",
        "This is important — ", "Listen closely — ",
    ]
    for prefix in prefixes:
        lower_first = hook_text[0].lower() + hook_text[1:] if hook_text else hook_text
        variations.add(f"{prefix}{lower_first}")

    suffixes = [
        " (and it's not what you think)", " — here's why",
        " — and the science backs it", " (most people miss this)",
        " — watch till the end", " — I wish I knew sooner",
    ]
    base = hook_text.rstrip(".")
    for suffix in suffixes:
        variations.add(f"{base}{suffix}")

    result = list(variations)
    random.shuffle(result)
    return result[:count]


async def update_hook_performance(
    session: AsyncSession,
    hook_id: uuid.UUID,
    views: float,
    retention: float,
    ctr: float,
    conversions: int,
    revenue: float,
) -> HookPerformance:
    stmt = select(HookPerformance).where(HookPerformance.hook_id == hook_id)
    result = await session.execute(stmt)
    perf = result.scalar_one_or_none()

    if perf is None:
        perf = HookPerformance(
            id=uuid.uuid4(),
            hook_id=hook_id,
            avg_views=views,
            avg_retention=retention,
            ctr=ctr,
            conversions=conversions,
            revenue=revenue,
            sample_size=1,
        )
        session.add(perf)
    else:
        n = perf.sample_size
        perf.avg_views = (perf.avg_views * n + views) / (n + 1)
        perf.avg_retention = (perf.avg_retention * n + retention) / (n + 1)
        perf.ctr = (perf.ctr * n + ctr) / (n + 1)
        perf.conversions = perf.conversions + conversions
        perf.revenue = perf.revenue + revenue
        perf.sample_size = n + 1

    perf.score = _calculate_hook_score(perf)
    await session.commit()
    await session.refresh(perf)
    return perf


def _calculate_hook_score(perf: HookPerformance) -> float:
    view_weight = 0.15
    retention_weight = 0.25
    ctr_weight = 0.30
    revenue_weight = 0.30

    view_norm = min(perf.avg_views / 100000, 1.0) if perf.avg_views > 0 else 0
    retention_norm = min(perf.avg_retention / 100, 1.0)
    ctr_norm = min(perf.ctr / 10, 1.0)
    revenue_norm = min(perf.revenue / 1000, 1.0) if perf.revenue > 0 else 0

    return (
        view_norm * view_weight
        + retention_norm * retention_weight
        + ctr_norm * ctr_weight
        + revenue_norm * revenue_weight
    )


async def create_hook_template(
    session: AsyncSession,
    *,
    niche: str,
    hook_text: str,
    emotion_type: str,
    intent_level: float,
    tags: list[str] | None = None,
) -> HookTemplate:
    hook = HookTemplate(
        id=uuid.uuid4(),
        niche=niche,
        hook_text=hook_text,
        emotion_type=emotion_type,
        intent_level=intent_level,
        is_active=True,
        tags=tags or [],
    )
    session.add(hook)
    await session.commit()
    await session.refresh(hook)
    return hook


async def get_hook_summary(session: AsyncSession) -> dict:
    total = (await session.execute(select(func.count(HookTemplate.id)))).scalar() or 0
    active = (
        await session.execute(
            select(func.count(HookTemplate.id)).where(HookTemplate.is_active == True)
        )
    ).scalar() or 0

    niche_counts = (
        await session.execute(
            select(HookTemplate.niche, func.count(HookTemplate.id))
            .group_by(HookTemplate.niche)
        )
    ).all()

    return {
        "total_hooks": total,
        "active_hooks": active,
        "hooks_by_niche": {n: c for n, c in niche_counts},
    }

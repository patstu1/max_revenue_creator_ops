import hashlib
import uuid
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.trend_item import TrendItem

logger = structlog.get_logger()


def calculate_freshness_score(detected_at: datetime | None) -> float:
    if detected_at is None:
        return 0.0
    now = datetime.now(timezone.utc)
    if detected_at.tzinfo is None:
        detected_at = detected_at.replace(tzinfo=timezone.utc)
    age_hours = (now - detected_at).total_seconds() / 3600
    if age_hours <= 1:
        return 1.0
    elif age_hours <= 6:
        return 0.9
    elif age_hours <= 12:
        return 0.8
    elif age_hours <= 24:
        return 0.7
    elif age_hours <= 48:
        return 0.5
    elif age_hours <= 72:
        return 0.3
    elif age_hours <= 168:
        return 0.15
    return 0.05


def calculate_velocity_score(
    engagement_estimate: float | None,
    age_hours: float | None,
) -> float:
    if not engagement_estimate or not age_hours or age_hours <= 0:
        return 0.0
    velocity = engagement_estimate / age_hours
    if velocity >= 10000:
        return 1.0
    elif velocity >= 5000:
        return 0.85
    elif velocity >= 1000:
        return 0.7
    elif velocity >= 500:
        return 0.5
    elif velocity >= 100:
        return 0.3
    elif velocity >= 10:
        return 0.15
    return 0.05


def calculate_buyer_intent_score(
    title: str | None = None,
    caption: str | None = None,
    hook_guess: str | None = None,
) -> float:
    text = " ".join(filter(None, [title, caption, hook_guess])).lower()
    if not text:
        return 0.0

    high_intent = [
        "buy", "purchase", "discount", "coupon", "deal", "sale",
        "link in bio", "link below", "check it out", "get yours",
        "limited time", "order now", "shop", "save", "code",
        "free trial", "sign up", "subscribe", "download",
    ]
    medium_intent = [
        "review", "best", "top", "recommend", "try", "worth it",
        "honest", "results", "before and after", "transformation",
        "routine", "protocol", "stack", "guide", "how to",
    ]
    low_intent = [
        "trend", "viral", "popular", "everyone", "new", "just dropped",
    ]

    score = 0.0
    for kw in high_intent:
        if kw in text:
            score += 0.12
    for kw in medium_intent:
        if kw in text:
            score += 0.06
    for kw in low_intent:
        if kw in text:
            score += 0.02

    return min(1.0, score)


def calculate_trend_score(
    freshness: float,
    velocity: float,
    buyer_intent: float,
    engagement_estimate: float | None = None,
    niche_fit: float = 0.5,
) -> float:
    engagement_norm = 0.0
    if engagement_estimate:
        if engagement_estimate >= 1_000_000:
            engagement_norm = 1.0
        elif engagement_estimate >= 100_000:
            engagement_norm = 0.8
        elif engagement_estimate >= 10_000:
            engagement_norm = 0.5
        elif engagement_estimate >= 1_000:
            engagement_norm = 0.3
        else:
            engagement_norm = 0.1

    return (
        freshness * 0.20
        + velocity * 0.20
        + buyer_intent * 0.25
        + engagement_norm * 0.15
        + niche_fit * 0.10
        + 0.10
    )


def generate_normalized_hash(
    platform: str | None,
    title: str | None,
    source_url: str | None,
) -> str:
    parts = [
        (platform or "").lower().strip(),
        (title or "").lower().strip()[:200],
        (source_url or "").lower().strip(),
    ]
    combined = "|".join(parts)
    return hashlib.sha256(combined.encode()).hexdigest()[:32]


async def dedupe_trend_items(
    session: AsyncSession, items: list[dict]
) -> list[dict]:
    deduped = []
    seen_hashes = set()

    existing_hashes = set()
    if items:
        hashes_to_check = [
            generate_normalized_hash(
                i.get("platform"), i.get("title"), i.get("source_url")
            )
            for i in items
        ]
        stmt = select(TrendItem.normalized_hash).where(
            TrendItem.normalized_hash.in_(hashes_to_check)
        )
        result = await session.execute(stmt)
        existing_hashes = {row[0] for row in result.all() if row[0]}

    for item in items:
        h = generate_normalized_hash(
            item.get("platform"), item.get("title"), item.get("source_url")
        )
        if h in seen_hashes or h in existing_hashes:
            continue
        seen_hashes.add(h)
        item["normalized_hash"] = h
        deduped.append(item)

    return deduped


async def score_and_rank_trends(
    session: AsyncSession,
    limit: int = 50,
    niche: str | None = None,
    platform: str | None = None,
    min_score: float = 0.0,
) -> list[dict]:
    stmt = select(TrendItem).order_by(desc(TrendItem.created_at)).limit(500)
    if niche:
        stmt = stmt.where(TrendItem.niche_guess == niche)
    if platform:
        stmt = stmt.where(TrendItem.platform == platform)

    result = await session.execute(stmt)
    items = result.scalars().all()

    scored = []
    for item in items:
        detected = item.detected_at or item.created_at
        freshness = calculate_freshness_score(detected)

        age_hours = 1.0
        if detected:
            if detected.tzinfo is None:
                detected = detected.replace(tzinfo=timezone.utc)
            age_hours = max(1.0, (datetime.now(timezone.utc) - detected).total_seconds() / 3600)

        velocity = calculate_velocity_score(
            getattr(item, "engagement_estimate", None),
            age_hours,
        )
        buyer_intent = calculate_buyer_intent_score(
            getattr(item, "title", None),
            getattr(item, "caption_text", None),
            getattr(item, "hook_guess", None),
        )

        score = calculate_trend_score(
            freshness=freshness,
            velocity=velocity,
            buyer_intent=buyer_intent,
            engagement_estimate=getattr(item, "engagement_estimate", None),
            niche_fit=0.5,
        )

        if score >= min_score:
            scored.append({
                "id": str(item.id),
                "platform": getattr(item, "platform", None),
                "title": getattr(item, "title", None),
                "trend_topic": getattr(item, "trend_topic", None),
                "niche_guess": getattr(item, "niche_guess", None),
                "source_url": getattr(item, "source_url", None),
                "freshness_score": round(freshness, 3),
                "velocity_score": round(velocity, 3),
                "buyer_intent_score": round(buyer_intent, 3),
                "trend_score": round(score, 3),
            })

    scored.sort(key=lambda x: x["trend_score"], reverse=True)
    return scored[:limit]

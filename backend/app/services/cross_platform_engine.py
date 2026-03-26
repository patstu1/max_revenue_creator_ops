"""Cross-Platform Reuse + Scaling Engine.

Handles variant replication across platforms and winner scaling logic.
"""
import uuid
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content_package import ContentPackage
from app.models.content_variant import ContentVariant
from app.models.post import Post

logger = structlog.get_logger()

PLATFORM_FORMAT_MAP = {
    "tiktok": {"max_duration": 60, "aspect": "9:16", "max_chars": 2200},
    "instagram_reels": {"max_duration": 90, "aspect": "9:16", "max_chars": 2200},
    "youtube_shorts": {"max_duration": 60, "aspect": "9:16", "max_chars": 5000},
    "facebook_reels": {"max_duration": 90, "aspect": "9:16", "max_chars": 2200},
    "snapchat_spotlight": {"max_duration": 60, "aspect": "9:16", "max_chars": 250},
    "pinterest": {"max_duration": 60, "aspect": "9:16", "max_chars": 500},
    "x": {"max_duration": 140, "aspect": "16:9", "max_chars": 280},
    "threads": {"max_duration": 0, "aspect": "any", "max_chars": 500},
}


async def find_winners(
    session: AsyncSession,
    min_views: int = 5000,
    min_engagement_rate: float = 0.05,
    lookback_days: int = 14,
    limit: int = 50,
) -> list[dict]:
    """Find high-performing content variants that are candidates for cross-platform replication."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

    stmt = (
        select(Post)
        .where(
            Post.posted_at >= cutoff,
            Post.status == "published",
        )
        .order_by(desc(Post.posted_at))
        .limit(limit * 3)
    )
    result = await session.execute(stmt)
    posts = result.scalars().all()

    winners = []
    for post in posts:
        meta = dict(getattr(post, "extra_data", {}) or {})
        views = int(meta.get("views", 0) or 0)
        likes = int(meta.get("likes", 0) or 0)
        comments = int(meta.get("comments", 0) or 0)
        shares = int(meta.get("shares", 0) or 0)
        if views < min_views:
            continue
        engagement_rate = 0.0
        if views > 0:
            total_eng = likes + comments + shares
            engagement_rate = total_eng / views

        if engagement_rate >= min_engagement_rate:
            winners.append({
                "post_id": str(post.id),
                "content_variant_id": str(getattr(post, "content_variant_id", "")) if getattr(post, "content_variant_id", None) else None,
                "content_package_id": str(post.content_package_id) if post.content_package_id else None,
                "platform": getattr(post, "platform_name", None) or str(getattr(post, "platform_id", "")),
                "account_id": str(post.account_id) if post.account_id else None,
                "views": views,
                "engagement_rate": round(engagement_rate, 4),
                "likes": likes,
                "comments": comments,
                "shares": shares,
                "revenue": float(getattr(post, "revenue_attributed", 0) or 0),
                "posted_at": post.posted_at.isoformat() if post.posted_at else None,
            })

    winners.sort(key=lambda x: x["engagement_rate"], reverse=True)
    return winners[:limit]


def generate_platform_variants(
    original_caption: str,
    original_platform: str,
    target_platforms: list[str],
) -> list[dict]:
    """Generate caption/format variants adapted for each target platform."""
    variants = []

    for target in target_platforms:
        if target == original_platform:
            continue

        spec = PLATFORM_FORMAT_MAP.get(target, {"max_chars": 2200, "aspect": "9:16"})
        adapted_caption = original_caption

        if len(adapted_caption) > spec["max_chars"]:
            adapted_caption = adapted_caption[: spec["max_chars"] - 3] + "..."

        if target == "x":
            lines = adapted_caption.split("\n")
            adapted_caption = lines[0][:277] + "..." if len(lines[0]) > 277 else lines[0]

        if target == "youtube_shorts" and not adapted_caption.startswith("#"):
            adapted_caption = adapted_caption + "\n\n#shorts"

        if target == "pinterest":
            if "link in bio" in adapted_caption.lower():
                adapted_caption = adapted_caption.replace("link in bio", "tap to learn more")

        variants.append({
            "target_platform": target,
            "adapted_caption": adapted_caption,
            "format_spec": spec,
            "needs_media_resize": spec["aspect"] != PLATFORM_FORMAT_MAP.get(original_platform, {}).get("aspect"),
        })

    return variants


async def replicate_winner(
    session: AsyncSession,
    content_variant_id: uuid.UUID,
    target_platforms: list[str],
) -> list[dict]:
    """Create new content variants from a winning variant for target platforms."""
    stmt = select(ContentVariant).where(ContentVariant.id == content_variant_id)
    result = await session.execute(stmt)
    original = result.scalar_one_or_none()

    if original is None:
        raise ValueError("Content variant not found")

    caption = getattr(original, "caption", "") or getattr(original, "script_body", "") or ""
    original_platform = getattr(original, "platform_name", "tiktok")

    platform_variants = generate_platform_variants(caption, original_platform, target_platforms)

    created = []
    for pv in platform_variants:
        new_variant = ContentVariant(
            id=uuid.uuid4(),
            content_package_id=original.content_package_id,
            variant_label=f"xplat_{pv['target_platform']}",
            hook_text=original.hook_text if hasattr(original, "hook_text") else None,
            script_body=pv["adapted_caption"],
            cta_text=original.cta_text if hasattr(original, "cta_text") else None,
        )
        session.add(new_variant)
        created.append({
            "variant_id": str(new_variant.id),
            "target_platform": pv["target_platform"],
            "adapted_caption_length": len(pv["adapted_caption"]),
            "needs_media_resize": pv["needs_media_resize"],
        })

    await session.commit()
    logger.info(
        "winner_replicated",
        original_id=str(content_variant_id),
        targets=target_platforms,
        created=len(created),
    )
    return created


async def compute_scaling_recommendations(
    session: AsyncSession,
    lookback_days: int = 14,
) -> list[dict]:
    """Analyze winners and generate scaling recommendations."""
    winners = await find_winners(session, lookback_days=lookback_days, limit=20)
    recommendations = []

    for w in winners:
        current_platform = w["platform"]
        all_platforms = list(PLATFORM_FORMAT_MAP.keys())
        target_platforms = [p for p in all_platforms if p != current_platform]

        rec = {
            "post_id": w["post_id"],
            "content_variant_id": w["content_variant_id"],
            "current_platform": current_platform,
            "views": w["views"],
            "engagement_rate": w["engagement_rate"],
            "revenue": w["revenue"],
            "action": "replicate",
            "target_platforms": target_platforms[:5],
            "priority": "high" if w["engagement_rate"] > 0.1 else "medium",
            "estimated_reach_multiplier": len(target_platforms),
        }

        if w["revenue"] > 100:
            rec["action"] = "scale_and_boost"
            rec["priority"] = "critical"
            rec["boost_budget_suggestion"] = min(w["revenue"] * 0.3, 500)

        recommendations.append(rec)

    recommendations.sort(key=lambda x: (0 if x["priority"] == "critical" else 1 if x["priority"] == "high" else 2, -x["engagement_rate"]))
    return recommendations


async def get_cross_platform_summary(session: AsyncSession) -> dict:
    """Summary stats for cross-platform activity."""
    total_posts = (await session.execute(select(func.count(Post.id)).where(Post.status == "published"))).scalar() or 0

    xplat_variants = (
        await session.execute(
            select(func.count(ContentVariant.id)).where(ContentVariant.variant_label.like("xplat_%"))
        )
    ).scalar() or 0

    return {
        "total_published_posts": total_posts,
        "cross_platform_variants": xplat_variants,
        "available_platforms": list(PLATFORM_FORMAT_MAP.keys()),
    }

import re
import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.extracted_pattern import ExtractedPattern
from app.models.pattern_cluster import PatternCluster
from app.models.system_setting import SystemSetting
from app.models.trend_item import TrendItem


WORD_RE = re.compile(r"[a-zA-Z0-9']+")


def _tokenize(text: str) -> list[str]:
    return [m.group(0).lower() for m in WORD_RE.finditer(text)]


def _contains_any(tokens: Sequence[str], words: set[str]) -> bool:
    token_set = set(tokens)
    return bool(token_set.intersection(words))


def _safe_avg(*values: float) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0


def _infer_hook_type(tokens: Sequence[str], title: str) -> str:
    if "?" in title:
        return "question_hook"
    if _contains_any(tokens, {"how", "step", "steps", "guide"}):
        return "how_to_hook"
    if _contains_any(tokens, {"top", "best", "ways", "secrets", "mistakes"}):
        return "list_hook"
    if _contains_any(tokens, {"shocking", "insane", "wild", "crazy"}):
        return "shock_hook"
    return "statement_hook"


def _infer_opening_structure(tokens: Sequence[str], title: str) -> str:
    if title.strip().endswith("?"):
        return "question_open"
    if _contains_any(tokens, {"how", "tutorial", "guide", "steps"}):
        return "instruction_open"
    if _contains_any(tokens, {"story", "journey", "before", "after"}):
        return "story_open"
    if _contains_any(tokens, {"warning", "stop", "avoid", "mistake", "risk"}):
        return "warning_open"
    return "direct_open"


def _infer_emotional_trigger(tokens: Sequence[str]) -> str:
    if _contains_any(tokens, {"urgent", "now", "limited", "fast", "asap"}):
        return "urgency"
    if _contains_any(tokens, {"fear", "risk", "warning", "avoid", "mistake"}):
        return "fear"
    if _contains_any(tokens, {"secret", "hidden", "why", "surprising"}):
        return "curiosity"
    if _contains_any(tokens, {"win", "growth", "success", "scale"}):
        return "aspiration"
    return "informational"


def _infer_topic_category(tokens: Sequence[str], tags: Sequence[str]) -> str:
    merged = set(tokens) | {t.lower() for t in tags}
    if merged.intersection({"ai", "automation", "chatgpt", "software", "tech"}):
        return "technology"
    if merged.intersection({"money", "revenue", "sales", "finance", "investing"}):
        return "finance"
    if merged.intersection({"health", "fitness", "diet", "wellness"}):
        return "health"
    if merged.intersection({"creator", "content", "social", "marketing"}):
        return "creator_marketing"
    return "general"


def _infer_narrative_format(tokens: Sequence[str]) -> str:
    if _contains_any(tokens, {"compare", "versus", "vs", "difference"}):
        return "comparison"
    if _contains_any(tokens, {"case", "study", "example"}):
        return "case_study"
    if _contains_any(tokens, {"story", "journey"}):
        return "storytelling"
    if _contains_any(tokens, {"step", "steps", "guide", "tutorial"}):
        return "tutorial"
    return "insight"


def _infer_cta_style(tokens: Sequence[str]) -> str:
    if _contains_any(tokens, {"buy", "shop", "deal", "offer"}):
        return "commercial"
    if _contains_any(tokens, {"subscribe", "follow", "join"}):
        return "subscribe"
    if _contains_any(tokens, {"download", "free", "template", "resource"}):
        return "lead_magnet"
    return "soft_engagement"


def _infer_visual_style(tokens: Sequence[str], tags: Sequence[str]) -> str:
    merged = set(tokens) | {t.lower() for t in tags}
    if merged.intersection({"before", "after", "transformation"}):
        return "before_after"
    if merged.intersection({"thread", "carousel", "slides"}):
        return "carousel"
    if merged.intersection({"video", "reel", "short"}):
        return "short_video"
    if merged.intersection({"chart", "graph", "data"}):
        return "data_visual"
    return "talking_head"


def _infer_pace_profile(word_count: int) -> str:
    if word_count < 8:
        return "fast_cut"
    if word_count < 20:
        return "balanced"
    return "detailed"


def _infer_caption_style(word_count: int) -> str:
    if word_count < 8:
        return "minimal"
    if word_count < 20:
        return "concise"
    return "long_form"


def _infer_asset_type(visual_style: str) -> str:
    if visual_style in {"short_video", "talking_head", "before_after"}:
        return "short_video"
    if visual_style == "carousel":
        return "carousel"
    return "image"


def _score_buyer_intent(tokens: Sequence[str]) -> float:
    score = 0.15
    if _contains_any(tokens, {"buy", "pricing", "deal", "sale", "offer"}):
        score += 0.45
    if _contains_any(tokens, {"best", "review", "compare", "vs"}):
        score += 0.2
    if _contains_any(tokens, {"how", "guide", "tutorial"}):
        score += 0.15
    return min(1.0, round(score, 4))


def _score_platform_fit(asset_type: str, trend_score: float) -> float:
    normalized = min(max(trend_score / 100.0, 0.0), 1.0)
    multiplier = 1.0 if asset_type == "short_video" else 0.85
    return round(min(1.0, normalized * multiplier + 0.1), 4)


def _score_monetization(buyer_intent: float, platform_fit: float, trend_score: float) -> float:
    trend_component = min(max(trend_score / 100.0, 0.0), 1.0)
    return round((buyer_intent * 0.5) + (platform_fit * 0.3) + (trend_component * 0.2), 4)


async def _get_or_create_cluster(
    session: AsyncSession,
    *,
    name: str,
    description: str,
    niche_id: uuid.UUID | None,
    platform_id: uuid.UUID | None,
) -> PatternCluster:
    stmt = select(PatternCluster).where(
        PatternCluster.name == name,
        PatternCluster.niche_id == niche_id,
        PatternCluster.platform_id == platform_id,
    )
    cluster = (await session.execute(stmt)).scalar_one_or_none()
    if cluster is not None:
        return cluster

    cluster = PatternCluster(
        name=name,
        description=description,
        niche_id=niche_id,
        platform_id=platform_id,
        pattern_count=0,
        avg_score=0.0,
        is_active=True,
    )
    session.add(cluster)
    await session.flush()
    return cluster


def _cluster_name(topic_category: str, hook_type: str) -> str:
    return f"{topic_category.replace('_', ' ').title()} / {hook_type.replace('_', ' ').title()}"


def _build_pattern_payload(item: TrendItem) -> dict:
    body = f"{item.title} {item.description or ''}".strip()
    tokens = _tokenize(body)
    tags = item.tags or []
    word_count = len(tokens)

    hook_type = _infer_hook_type(tokens, item.title)
    opening_structure = _infer_opening_structure(tokens, item.title)
    emotional_trigger = _infer_emotional_trigger(tokens)
    topic_category = _infer_topic_category(tokens, tags)
    narrative_format = _infer_narrative_format(tokens)
    cta_style = _infer_cta_style(tokens)
    visual_style = _infer_visual_style(tokens, tags)
    pace_profile = _infer_pace_profile(word_count)
    caption_style = _infer_caption_style(word_count)
    asset_type = _infer_asset_type(visual_style)
    estimated_length_seconds = max(8, min(90, int((word_count / 2.4) + 8)))

    buyer_intent_score = _score_buyer_intent(tokens)
    platform_fit_score = _score_platform_fit(asset_type, item.trending_score)
    monetization_suitability_score = _score_monetization(
        buyer_intent_score,
        platform_fit_score,
        item.trending_score,
    )

    return {
        "source_content_url": item.url,
        "hook_type": hook_type,
        "opening_structure": opening_structure,
        "emotional_trigger": emotional_trigger,
        "topic_category": topic_category,
        "narrative_format": narrative_format,
        "cta_style": cta_style,
        "visual_style": visual_style,
        "pace_profile": pace_profile,
        "caption_style": caption_style,
        "asset_type": asset_type,
        "estimated_length_seconds": estimated_length_seconds,
        "buyer_intent_score": buyer_intent_score,
        "platform_fit_score": platform_fit_score,
        "monetization_suitability_score": monetization_suitability_score,
        "platform_id": item.platform_id,
        "niche_id": item.niche_id,
        "raw_data": {
            "trend_item_title": item.title,
            "trend_score": item.trending_score,
            "freshness_score": item.freshness_score,
            "tokens": tokens[:40],
            "tags": tags,
        },
    }


async def extract_patterns_from_trends(
    session: AsyncSession,
    *,
    limit: int = 100,
) -> dict:
    pending_stmt = (
        select(TrendItem)
        .where(TrendItem.is_processed == False)  # noqa: E712
        .order_by(desc(TrendItem.trending_score), desc(TrendItem.discovered_at))
        .limit(limit)
    )
    trend_items = (await session.execute(pending_stmt)).scalars().all()

    extracted_count = 0
    cluster_touch_count = 0

    for item in trend_items:
        existing = (
            await session.execute(
                select(ExtractedPattern.id).where(ExtractedPattern.trend_item_id == item.id)
            )
        ).scalar_one_or_none()
        if existing is not None:
            item.is_processed = True
            continue

        payload = _build_pattern_payload(item)
        cluster_name = _cluster_name(payload["topic_category"], payload["hook_type"])
        cluster_description = (
            f"{payload['topic_category']} patterns using {payload['hook_type']} openings"
        )
        cluster = await _get_or_create_cluster(
            session,
            name=cluster_name,
            description=cluster_description,
            niche_id=item.niche_id,
            platform_id=item.platform_id,
        )

        pattern = ExtractedPattern(
            trend_item_id=item.id,
            cluster_id=cluster.id,
            **payload,
        )
        session.add(pattern)
        item.is_processed = True

        extracted_count += 1
        cluster_touch_count += 1

    if cluster_touch_count > 0:
        clusters = (await session.execute(select(PatternCluster))).scalars().all()
        for cluster in clusters:
            cluster_patterns = (
                await session.execute(
                    select(
                        func.count(ExtractedPattern.id),
                        func.avg(ExtractedPattern.monetization_suitability_score),
                    ).where(ExtractedPattern.cluster_id == cluster.id)
                )
            ).one()
            cluster.pattern_count = int(cluster_patterns[0] or 0)
            cluster.avg_score = float(cluster_patterns[1] or 0.0)

    await session.commit()
    return {
        "processed_items": len(trend_items),
        "extracted_patterns": extracted_count,
        "cluster_updates": cluster_touch_count,
    }


async def run_daily_winner_report(session: AsyncSession) -> dict:
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    stmt = (
        select(ExtractedPattern)
        .where(ExtractedPattern.created_at >= since)
        .order_by(desc(ExtractedPattern.monetization_suitability_score), desc(ExtractedPattern.created_at))
        .limit(10)
    )
    winners = (await session.execute(stmt)).scalars().all()

    winner_payload = [
        {
            "pattern_id": str(p.id),
            "trend_item_id": str(p.trend_item_id) if p.trend_item_id else None,
            "hook_type": p.hook_type,
            "topic_category": p.topic_category,
            "narrative_format": p.narrative_format,
            "cta_style": p.cta_style,
            "asset_type": p.asset_type,
            "buyer_intent_score": p.buyer_intent_score,
            "platform_fit_score": p.platform_fit_score,
            "monetization_suitability_score": p.monetization_suitability_score,
            "created_at": p.created_at.isoformat(),
        }
        for p in winners
    ]

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "window_hours": 24,
        "winner_count": len(winner_payload),
        "winners": winner_payload,
    }

    setting_key = "reports.pattern_daily_winner.latest"
    existing_setting = (
        await session.execute(select(SystemSetting).where(SystemSetting.key == setting_key))
    ).scalar_one_or_none()

    if existing_setting is None:
        existing_setting = SystemSetting(
            key=setting_key,
            value=summary,
            category="reports",
            description="Latest daily winner report for extracted patterns",
            is_secret=False,
        )
        session.add(existing_setting)
    else:
        existing_setting.value = summary

    await session.commit()
    return summary


async def get_latest_daily_winner_report(session: AsyncSession) -> dict:
    setting = (
        await session.execute(
            select(SystemSetting).where(SystemSetting.key == "reports.pattern_daily_winner.latest")
        )
    ).scalar_one_or_none()
    if setting is None:
        return {
            "generated_at": None,
            "window_hours": 24,
            "winner_count": 0,
            "winners": [],
        }
    return setting.value

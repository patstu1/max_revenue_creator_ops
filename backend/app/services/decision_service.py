"""Winner / loser evaluation and ads-ready promotion."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.revenue_loop import ContentDecision, ContentItem
from app.services import revenue_loop_attribution_service, revenue_webhooks

logger = structlog.get_logger()


def _should_low_cvr_kill(clicks: int, conversions: int, profit_cents: int) -> bool:
    if not settings.REVENUE_LOOP_LOW_CVR_KILLSWITCH_ENABLED:
        return False
    if clicks < int(settings.REVENUE_LOOP_LOW_CVR_MIN_CLICKS):
        return False
    cvr = (float(conversions) / float(clicks)) if clicks > 0 else 0.0
    if cvr > float(settings.REVENUE_LOOP_LOW_CVR_MAX_CVR):
        return False
    return profit_cents <= 0


def _effective_winner_thresholds(session: Session) -> tuple[int, int, int]:
    min_profit = int(settings.REVENUE_LOOP_WINNER_MIN_PROFIT_CENTS)
    min_clicks = int(settings.REVENUE_LOOP_WINNER_MIN_CLICKS)
    min_conversions = int(settings.REVENUE_LOOP_WINNER_MIN_CONVERSIONS)
    if not settings.REVENUE_LOOP_DYNAMIC_THRESHOLDS_ENABLED:
        return min_profit, min_clicks, min_conversions

    since = datetime.now(timezone.utc) - timedelta(days=30)
    avg = session.scalar(
        select(func.coalesce(func.avg(ContentItem.attributed_clicks), 0)).where(
            ContentItem.status.in_(("posted", "winner", "loser")),
            ContentItem.updated_at >= since,
        )
    )
    avg_f = float(avg or 0)
    frac = float(settings.REVENUE_LOOP_DYNAMIC_CLICKS_FRACTION)
    dyn_clicks = max(min_clicks, int(avg_f * frac))
    cap = max(min_clicks * 3, min_clicks + 75)
    dyn_clicks = min(dyn_clicks, cap)
    return min_profit, dyn_clicks, min_conversions


def evaluate_content(session: Session, content_id: uuid.UUID) -> ContentDecision:
    item = session.get(ContentItem, content_id)
    if item is None:
        raise ValueError("content not found")
    if item.status not in ("posted", "winner", "loser"):
        raise ValueError("content not eligible for evaluation")

    revenue_loop_attribution_service.refresh_attribution_aggregates(session, content_id)
    session.refresh(item)

    profit = int(item.revenue_cents) - int(item.cost_cents)
    min_profit, min_clicks, min_conversions = _effective_winner_thresholds(session)
    clicks = int(item.attributed_clicks or 0)
    conversions = int(item.attributed_conversions or 0)
    cvr = (conversions / clicks) if clicks > 0 else 0.0

    if _should_low_cvr_kill(clicks, conversions, profit):
        dtype = "loser"
        reason = (
            f"low_cvr_killswitch: cvr={cvr:.6f} <= {float(settings.REVENUE_LOOP_LOW_CVR_MAX_CVR):.6f} "
            f"with clicks={clicks} >= {int(settings.REVENUE_LOOP_LOW_CVR_MIN_CLICKS)} and "
            f"non-positive profit={profit}"
        )
    elif profit >= min_profit:
        dtype = "winner"
        reason = (
            f"profit {profit} cents >= {min_profit} "
            f"(revenue_cents={item.revenue_cents} cost_cents={item.cost_cents})"
        )
    elif clicks >= min_clicks and conversions >= min_conversions:
        dtype = "winner"
        reason = (
            f"attribution thresholds: clicks {clicks} >= {min_clicks} and "
            f"conversions {conversions} >= {min_conversions} "
            f"(profit {profit} cents)"
        )
    else:
        dtype = "loser"
        reason = (
            f"did not meet profit (>={min_profit} cents) or click/conversion "
            f"(clicks>={min_clicks}, conversions>={min_conversions}); "
            f"profit={profit} clicks={clicks} conversions={conversions} cvr={cvr:.6f}"
        )

    dec = ContentDecision(
        id=uuid.uuid4(),
        content_id=content_id,
        decision_type=dtype,
        reason=reason,
    )
    session.add(dec)
    item.status = dtype
    session.flush()

    logger.info(
        "revenue_loop_decision_made",
        content_id=str(content_id),
        decision_type=dtype,
        reason=reason,
    )
    return dec


def evaluate_all_content(session: Session) -> dict[str, int]:
    rows = (
        session.execute(
            select(ContentItem).where(ContentItem.status == "posted")
        )
        .scalars()
        .all()
    )
    count = 0
    for row in rows:
        evaluate_content(session, row.id)
        count += 1
    return {"evaluated": count}


def promote_winners(session: Session) -> dict[str, int]:
    """
    Mark items with latest decision winner as status=winner and ready_for_ads=true.
    """
    rows = (
        session.execute(
            select(ContentItem).where(ContentItem.status == "winner")
        )
        .scalars()
        .all()
    )
    n = 0
    payload: list[dict] = []
    for item in rows:
        newly = not item.ready_for_ads
        item.ready_for_ads = True
        item.status = "winner"
        n += 1
        if newly:
            payload.append(
                {
                    "content_id": str(item.id),
                    "account_id": str(item.account_id) if item.account_id else None,
                    "platform": item.platform,
                    "bitly_link": item.bitly_link,
                    "video_url": item.video_url,
                    "profit_cents": int(item.revenue_cents) - int(item.cost_cents),
                    "attributed_clicks": int(item.attributed_clicks),
                    "attributed_conversions": int(item.attributed_conversions),
                }
            )
        logger.info(
            "revenue_loop_winner_promoted",
            content_id=str(item.id),
            ready_for_ads=True,
        )
    session.flush()
    revenue_webhooks.emit_ads_ready_batch(payload)
    return {"promoted": n}

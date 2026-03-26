"""Winner / loser evaluation and ads-ready promotion."""

from __future__ import annotations

import uuid

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.revenue_loop import ContentDecision, ContentItem
from app.services import revenue_loop_attribution_service

logger = structlog.get_logger()


def evaluate_content(session: Session, content_id: uuid.UUID) -> ContentDecision:
    item = session.get(ContentItem, content_id)
    if item is None:
        raise ValueError("content not found")
    if item.status not in ("posted", "winner", "loser"):
        raise ValueError("content not eligible for evaluation")

    revenue_loop_attribution_service.refresh_attribution_aggregates(session, content_id)
    session.refresh(item)

    profit = int(item.revenue_cents) - int(item.cost_cents)
    min_profit = settings.REVENUE_LOOP_WINNER_MIN_PROFIT_CENTS
    min_clicks = settings.REVENUE_LOOP_WINNER_MIN_CLICKS
    min_conversions = settings.REVENUE_LOOP_WINNER_MIN_CONVERSIONS

    if profit >= min_profit:
        dtype = "winner"
        reason = (
            f"profit {profit} cents >= {min_profit} "
            f"(revenue_cents={item.revenue_cents} cost_cents={item.cost_cents})"
        )
    elif item.attributed_clicks >= min_clicks and item.attributed_conversions >= min_conversions:
        dtype = "winner"
        reason = (
            f"attribution thresholds: clicks {item.attributed_clicks} >= {min_clicks} and "
            f"conversions {item.attributed_conversions} >= {min_conversions} "
            f"(profit {profit} cents)"
        )
    else:
        dtype = "loser"
        reason = (
            f"did not meet profit (>={min_profit} cents) or click/conversion "
            f"(clicks>={min_clicks}, conversions>={min_conversions}); "
            f"profit={profit} clicks={item.attributed_clicks} conversions={item.attributed_conversions}"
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
    for item in rows:
        item.ready_for_ads = True
        item.status = "winner"
        n += 1
        logger.info(
            "revenue_loop_winner_promoted",
            content_id=str(item.id),
            ready_for_ads=True,
        )
    session.flush()
    return {"promoted": n}

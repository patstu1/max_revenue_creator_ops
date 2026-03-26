"""Click, conversion, revenue, and cost attribution for the verified revenue loop."""

from __future__ import annotations

import uuid
from typing import Any

import structlog
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.revenue_loop import (
    ContentItem,
    RLClick,
    RLContentPost,
    RLConversion,
    RLCostEvent,
    RLRevenueEvent,
)

logger = structlog.get_logger()


def refresh_attribution_aggregates(session: Session, content_id: uuid.UUID) -> None:
    """Recompute denormalized counters on content_items from event tables (source of truth)."""
    clicks = (
        session.scalar(select(func.count()).select_from(RLClick).where(RLClick.content_id == content_id))
        or 0
    )
    convs = (
        session.scalar(
            select(func.count()).select_from(RLConversion).where(RLConversion.content_id == content_id)
        )
        or 0
    )
    revenue = (
        session.scalar(
            select(func.coalesce(func.sum(RLRevenueEvent.amount_cents), 0)).where(
                RLRevenueEvent.content_id == content_id
            )
        )
        or 0
    )
    cost = (
        session.scalar(
            select(func.coalesce(func.sum(RLCostEvent.amount_cents), 0)).where(
                RLCostEvent.content_id == content_id
            )
        )
        or 0
    )

    item = session.get(ContentItem, content_id)
    if item is None:
        return
    item.attributed_clicks = int(clicks)
    item.attributed_conversions = int(convs)
    item.revenue_cents = int(revenue)
    item.cost_cents = int(cost)
    # Legacy columns: mirror attribution for existing dashboards / winners API.
    item.views = int(clicks)
    item.likes = int(convs)
    profit = int(revenue) - int(cost)
    item.comments = min(max(profit // 100, 0), 2_000_000_000)
    session.flush()


def record_generation_cost_if_absent(session: Session, content_id: uuid.UUID) -> None:
    key = f"rl_cost:generation:{content_id}"
    existing = session.scalar(select(RLCostEvent.id).where(RLCostEvent.idempotency_key == key).limit(1))
    if existing is not None:
        return
    session.add(
        RLCostEvent(
            id=uuid.uuid4(),
            idempotency_key=key,
            content_id=content_id,
            post_id=None,
            cost_type="generation",
            amount_cents=settings.REVENUE_LOOP_CONTENT_GEN_COST_CENTS,
            currency="USD",
        )
    )
    session.flush()
    refresh_attribution_aggregates(session, content_id)


def record_posting_cost_if_absent(session: Session, content_id: uuid.UUID, post_id: uuid.UUID) -> None:
    key = f"rl_cost:posting:{post_id}"
    existing = session.scalar(select(RLCostEvent.id).where(RLCostEvent.idempotency_key == key).limit(1))
    if existing is not None:
        return
    session.add(
        RLCostEvent(
            id=uuid.uuid4(),
            idempotency_key=key,
            content_id=content_id,
            post_id=post_id,
            cost_type="posting",
            amount_cents=settings.REVENUE_LOOP_POSTING_COST_CENTS,
            currency="USD",
        )
    )
    session.flush()
    refresh_attribution_aggregates(session, content_id)


def record_click(
    session: Session,
    *,
    content_id: uuid.UUID,
    post_id: uuid.UUID,
    referrer: str | None = None,
) -> RLClick:
    post = session.get(RLContentPost, post_id)
    if post is None or post.content_id != content_id:
        raise ValueError("invalid content_id/post_id pair")

    row = RLClick(
        id=uuid.uuid4(),
        content_id=content_id,
        post_id=post_id,
        referrer=referrer,
    )
    session.add(row)
    session.flush()
    refresh_attribution_aggregates(session, content_id)
    logger.info("rl_click_recorded", content_id=str(content_id), post_id=str(post_id))
    return row


def ingest_conversion(
    session: Session,
    *,
    idempotency_key: str,
    content_id: uuid.UUID,
    post_id: uuid.UUID,
    offer_id: uuid.UUID | None,
    extra: dict[str, Any] | None = None,
    external_txn_id: str | None = None,
) -> tuple[RLConversion, bool]:
    existing = session.scalar(
        select(RLConversion).where(RLConversion.idempotency_key == idempotency_key).limit(1)
    )
    if existing is not None:
        return existing, False

    post = session.get(RLContentPost, post_id)
    if post is None or post.content_id != content_id:
        raise ValueError("invalid content_id/post_id pair")

    row = RLConversion(
        id=uuid.uuid4(),
        idempotency_key=idempotency_key,
        content_id=content_id,
        post_id=post_id,
        offer_id=offer_id,
        extra=extra,
        external_txn_id=external_txn_id,
    )
    session.add(row)
    session.flush()
    refresh_attribution_aggregates(session, content_id)
    logger.info(
        "rl_conversion_ingested",
        content_id=str(content_id),
        post_id=str(post_id),
        idempotency_key=idempotency_key[:80],
    )
    return row, True


def ingest_revenue_event(
    session: Session,
    *,
    idempotency_key: str,
    content_id: uuid.UUID,
    post_id: uuid.UUID,
    offer_id: uuid.UUID | None,
    amount_cents: int,
    currency: str = "USD",
    external_txn_id: str | None = None,
) -> tuple[RLRevenueEvent, bool]:
    existing = session.scalar(
        select(RLRevenueEvent).where(RLRevenueEvent.idempotency_key == idempotency_key).limit(1)
    )
    if existing is not None:
        return existing, False

    post = session.get(RLContentPost, post_id)
    if post is None or post.content_id != content_id:
        raise ValueError("invalid content_id/post_id pair")

    row = RLRevenueEvent(
        id=uuid.uuid4(),
        idempotency_key=idempotency_key,
        content_id=content_id,
        post_id=post_id,
        offer_id=offer_id,
        amount_cents=amount_cents,
        currency=currency,
        external_txn_id=external_txn_id,
    )
    session.add(row)
    session.flush()
    refresh_attribution_aggregates(session, content_id)
    logger.info(
        "rl_revenue_ingested",
        content_id=str(content_id),
        amount_cents=amount_cents,
        idempotency_key=idempotency_key[:80],
    )
    return row, True


def profit_summary_totals(session: Session) -> dict[str, int]:
    total_rev = session.scalar(select(func.coalesce(func.sum(RLRevenueEvent.amount_cents), 0))) or 0
    total_cost = session.scalar(select(func.coalesce(func.sum(RLCostEvent.amount_cents), 0))) or 0
    profit = int(total_rev) - int(total_cost)
    return {
        "total_revenue_cents": int(total_rev),
        "total_cost_cents": int(total_cost),
        "total_profit_cents": profit,
    }


def revenue_winners_rows(session: Session, *, limit: int = 100) -> list[ContentItem]:
    """Content items with positive profit (from rl_* sums), ordered by profit descending."""
    rev_sub = (
        select(
            RLRevenueEvent.content_id.label("cid"),
            func.sum(RLRevenueEvent.amount_cents).label("total_rev"),
        )
        .group_by(RLRevenueEvent.content_id)
        .subquery()
    )
    cost_sub = (
        select(
            RLCostEvent.content_id.label("cid"),
            func.sum(RLCostEvent.amount_cents).label("total_cost"),
        )
        .group_by(RLCostEvent.content_id)
        .subquery()
    )
    profit_expr = func.coalesce(rev_sub.c.total_rev, 0) - func.coalesce(cost_sub.c.total_cost, 0)
    rows = (
        session.execute(
            select(ContentItem)
            .outerjoin(rev_sub, ContentItem.id == rev_sub.c.cid)
            .outerjoin(cost_sub, ContentItem.id == cost_sub.c.cid)
            .where(ContentItem.status.in_(("posted", "winner", "loser")))
            .where(profit_expr > 0)
            .order_by(profit_expr.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    out = list(rows)
    for item in out:
        refresh_attribution_aggregates(session, item.id)
    return out


def refresh_content_aggregates(session: Session, content_id: uuid.UUID) -> None:
    """Alias for Stripe integration (same as refresh_attribution_aggregates)."""
    refresh_attribution_aggregates(session, content_id)

"""Click, conversion, revenue, and cost attribution for the verified revenue loop."""

from __future__ import annotations

import uuid
from typing import Any

import structlog
from sqlalchemy import func, select
from sqlalchemy.orm import Session, attributes

from app.config import settings
from app.models.revenue_loop import (
    ContentItem,
    RLClick,
    RLContentPost,
    RLConversion,
    RLCostEvent,
    RLRevenueEvent,
)
from app.models.canonical_attribution import CanonicalAttributionEvent, CheckoutSession

logger = structlog.get_logger()


def _maybe_owned_high_click_hook(session: Session, content_id: uuid.UUID) -> None:
    from app.services import revenue_webhooks

    if not settings.REVENUE_LOOP_OWNED_CHANNEL_WEBHOOK_ENABLED:
        return
    item = session.get(ContentItem, content_id)
    if item is None:
        return
    thr = max(1, int(settings.REVENUE_LOOP_OWNED_HIGH_CLICK_THRESHOLD))
    if int(item.attributed_clicks) < thr:
        return
    meta = dict(item.machine_meta or {})
    if meta.get("owned_hook_high_click_sent"):
        return
    meta["owned_hook_high_click_sent"] = True
    item.machine_meta = meta
    attributes.flag_modified(item, "machine_meta")
    revenue_webhooks.emit_owned_channel_signal(
        "revenue_loop_high_clicks",
        {
            "content_id": str(item.id),
            "account_id": str(item.account_id) if item.account_id else None,
            "clicks": int(item.attributed_clicks),
            "conversions": int(item.attributed_conversions),
        },
    )


def _maybe_owned_conversion_hook(session: Session, content_id: uuid.UUID) -> None:
    from app.services import revenue_webhooks

    if not settings.REVENUE_LOOP_OWNED_CHANNEL_WEBHOOK_ENABLED:
        return
    item = session.get(ContentItem, content_id)
    if item is None:
        return
    revenue_webhooks.emit_owned_channel_signal(
        "revenue_loop_conversion",
        {
            "content_id": str(item.id),
            "account_id": str(item.account_id) if item.account_id else None,
            "conversions": int(item.attributed_conversions),
            "revenue_cents": int(item.revenue_cents),
        },
    )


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
    variant_id: uuid.UUID | None = None,
    publish_job_id: uuid.UUID | None = None,
    channel_account_id: uuid.UUID | None = None,
    offer_id: uuid.UUID | None = None,
    landing_page_id: uuid.UUID | None = None,
    funnel_id: uuid.UUID | None = None,
    redirect_event_id: uuid.UUID | None = None,
) -> RLClick:
    post = session.get(RLContentPost, post_id)
    if post is None or post.content_id != content_id:
        raise ValueError("invalid content_id/post_id pair")

    row = RLClick(
        id=uuid.uuid4(),
        content_id=content_id,
        post_id=post_id,
        referrer=referrer,
        variant_id=variant_id,
        publish_job_id=publish_job_id,
        channel_account_id=channel_account_id,
        offer_id=offer_id,
        landing_page_id=landing_page_id,
        funnel_id=funnel_id,
        redirect_event_id=redirect_event_id,
    )
    session.add(row)
    session.flush()
    refresh_attribution_aggregates(session, content_id)
    _maybe_owned_high_click_hook(session, content_id)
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
    variant_id: uuid.UUID | None = None,
    publish_job_id: uuid.UUID | None = None,
    channel_account_id: uuid.UUID | None = None,
    landing_page_id: uuid.UUID | None = None,
    funnel_id: uuid.UUID | None = None,
    redirect_event_id: uuid.UUID | None = None,
    checkout_session_id: uuid.UUID | None = None,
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
        variant_id=variant_id,
        publish_job_id=publish_job_id,
        channel_account_id=channel_account_id,
        landing_page_id=landing_page_id,
        funnel_id=funnel_id,
        redirect_event_id=redirect_event_id,
        checkout_session_id=checkout_session_id,
    )
    session.add(row)
    session.flush()
    refresh_attribution_aggregates(session, content_id)
    _maybe_owned_conversion_hook(session, content_id)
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
    variant_id: uuid.UUID | None = None,
    publish_job_id: uuid.UUID | None = None,
    channel_account_id: uuid.UUID | None = None,
    landing_page_id: uuid.UUID | None = None,
    funnel_id: uuid.UUID | None = None,
    redirect_event_id: uuid.UUID | None = None,
    checkout_session_id: uuid.UUID | None = None,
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
        variant_id=variant_id,
        publish_job_id=publish_job_id,
        channel_account_id=channel_account_id,
        landing_page_id=landing_page_id,
        funnel_id=funnel_id,
        redirect_event_id=redirect_event_id,
        checkout_session_id=checkout_session_id,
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


def record_redirect_event(
    session: Session,
    *,
    idempotency_key: str,
    content_id: uuid.UUID,
    post_id: uuid.UUID,
    channel_account_id: uuid.UUID | None = None,
    offer_id: uuid.UUID | None = None,
    landing_page_id: uuid.UUID | None = None,
    funnel_id: uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
) -> CanonicalAttributionEvent:
    existing = session.scalar(
        select(CanonicalAttributionEvent)
        .where(CanonicalAttributionEvent.idempotency_key == idempotency_key)
        .limit(1)
    )
    if existing is not None:
        return existing
    event = CanonicalAttributionEvent(
        id=uuid.uuid4(),
        event_type="redirect_clicked",
        source_system="automation_redirect",
        source_event_id=f"{content_id}:{post_id}",
        idempotency_key=idempotency_key,
        content_id=content_id,
        post_id=post_id,
        channel_account_id=channel_account_id,
        offer_id=offer_id,
        landing_page_id=landing_page_id,
        funnel_id=funnel_id,
        payload=payload or {},
    )
    session.add(event)
    session.flush()
    return event


def record_checkout_session(
    session: Session,
    *,
    provider_session_id: str,
    content_id: uuid.UUID,
    post_id: uuid.UUID,
    amount_cents: int,
    currency: str = "USD",
    channel_account_id: uuid.UUID | None = None,
    offer_id: uuid.UUID | None = None,
    landing_page_id: uuid.UUID | None = None,
    funnel_id: uuid.UUID | None = None,
    redirect_event_id: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> CheckoutSession:
    existing = session.scalar(
        select(CheckoutSession)
        .where(
            CheckoutSession.provider == "stripe",
            CheckoutSession.provider_session_id == provider_session_id,
        )
        .limit(1)
    )
    if existing is not None:
        return existing
    row = CheckoutSession(
        id=uuid.uuid4(),
        provider="stripe",
        provider_session_id=provider_session_id,
        status="created",
        content_id=content_id,
        post_id=post_id,
        channel_account_id=channel_account_id,
        offer_id=offer_id,
        landing_page_id=landing_page_id,
        funnel_id=funnel_id,
        redirect_event_id=redirect_event_id,
        amount_cents=amount_cents,
        currency=currency,
        checkout_metadata=metadata or {},
    )
    session.add(row)
    session.flush()
    return row


def record_canonical_event(
    session: Session,
    *,
    event_type: str,
    source_system: str,
    idempotency_key: str,
    content_id: uuid.UUID | None = None,
    post_id: uuid.UUID | None = None,
    offer_id: uuid.UUID | None = None,
    channel_account_id: uuid.UUID | None = None,
    redirect_event_id: uuid.UUID | None = None,
    checkout_session_id: uuid.UUID | None = None,
    conversion_id: uuid.UUID | None = None,
    revenue_event_id: uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
    source_event_id: str | None = None,
) -> CanonicalAttributionEvent:
    existing = session.scalar(
        select(CanonicalAttributionEvent)
        .where(CanonicalAttributionEvent.idempotency_key == idempotency_key)
        .limit(1)
    )
    if existing is not None:
        return existing
    row = CanonicalAttributionEvent(
        id=uuid.uuid4(),
        event_type=event_type,
        source_system=source_system,
        source_event_id=source_event_id,
        idempotency_key=idempotency_key,
        content_id=content_id,
        post_id=post_id,
        offer_id=offer_id,
        channel_account_id=channel_account_id,
        redirect_event_id=redirect_event_id,
        checkout_session_id=checkout_session_id,
        conversion_id=conversion_id,
        revenue_event_id=revenue_event_id,
        payload=payload or {},
    )
    session.add(row)
    session.flush()
    return row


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

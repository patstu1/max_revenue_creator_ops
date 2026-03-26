"""Refresh attributed metrics from click/conversion/revenue/cost events; snapshot performance_logs."""

from __future__ import annotations

import uuid

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.revenue_loop import ContentItem, PerformanceLog
from app.services import revenue_loop_attribution_service

logger = structlog.get_logger()


def fetch_metrics(session: Session, content_id: uuid.UUID) -> dict[str, int]:
    """
    Recompute attribution aggregates from rl_* event tables (source of truth), mirror legacy
    views/likes/comments on content_items, and append a performance_logs snapshot.
    """
    item = session.get(ContentItem, content_id)
    if item is None:
        raise ValueError(f"content {content_id} not found")
    if item.status != "posted":
        return {"views": item.views, "likes": item.likes, "comments": item.comments}

    revenue_loop_attribution_service.refresh_attribution_aggregates(session, content_id)
    session.refresh(item)

    views = item.attributed_clicks
    likes = item.attributed_conversions
    comments = item.comments

    log = PerformanceLog(
        id=uuid.uuid4(),
        content_id=content_id,
        views=views,
        likes=likes,
        comments=comments,
    )
    session.add(log)
    session.flush()

    logger.info(
        "revenue_loop_metrics_updated",
        content_id=str(content_id),
        views=views,
        likes=likes,
        comments=comments,
        attributed_clicks=views,
        attributed_conversions=likes,
        revenue_cents=item.revenue_cents,
        cost_cents=item.cost_cents,
    )
    return {"views": views, "likes": likes, "comments": comments}


def update_metrics_for_all_posted(session: Session) -> dict[str, int]:
    rows = (
        session.execute(select(ContentItem).where(ContentItem.status == "posted"))
        .scalars()
        .all()
    )
    n = 0
    for row in rows:
        fetch_metrics(session, row.id)
        n += 1
    return {"items_updated": n}

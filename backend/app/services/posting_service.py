"""Simulate platform posting and attach Bitly-tracked links."""

from __future__ import annotations

import uuid

import structlog
from sqlalchemy.orm import Session

from app.config import settings
from app.models.revenue_loop import ContentItem, RLContentPost
from app.services import link_service, revenue_loop_attribution_service

logger = structlog.get_logger()


def post_content(session: Session, item: ContentItem) -> ContentItem:
    """
    Simulate successful IG/TikTok publish: create rl_content_posts row (post_id),
    set a stable synthetic video URL, build API track URL for Bitly, record posting cost.
    """
    if item.status != "draft":
        return item

    synthetic = (
        f"https://cdn.creator-ops.local/sim/{item.platform}/{item.id}.mp4"
    )
    item.video_url = synthetic

    post = RLContentPost(id=uuid.uuid4(), content_id=item.id)
    session.add(post)
    session.flush()
    item.content_post_id = post.id

    base = settings.PUBLIC_API_BASE_URL.rstrip("/")
    long_url = f"{base}/api/automation/track/redirect/{item.id}/{post.id}"
    item.bitly_link = link_service.create_bitly_link(long_url)
    item.status = "posted"
    session.flush()

    revenue_loop_attribution_service.record_posting_cost_if_absent(session, item.id, post.id)

    logger.info(
        "revenue_loop_content_posted",
        content_id=str(item.id),
        post_id=str(post.id),
        platform=item.platform,
        bitly=item.bitly_link,
        video_url=item.video_url,
    )
    return item


def fetch_next_drafts(session: Session, limit: int = 10) -> list[ContentItem]:
    from sqlalchemy import select

    rows = (
        session.execute(
            select(ContentItem)
            .where(ContentItem.status == "draft")
            .order_by(ContentItem.created_at.asc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return list(rows)

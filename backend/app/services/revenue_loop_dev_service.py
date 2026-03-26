"""Local/dev helpers for Stripe revenue-loop proof (no production use)."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.revenue_loop import ContentItem, RLContentPost
from app.services import revenue_loop_attribution_service


def create_posted_content_for_stripe_proof(session: Session) -> tuple[uuid.UUID, uuid.UUID]:
    """
    Insert one posted ContentItem + RLContentPost + generation/posting cost rows.
    Returns (content_id, post_id) suitable for Checkout metadata.
    """
    cid = uuid.uuid4()
    pid = uuid.uuid4()

    item = ContentItem(
        id=cid,
        platform="instagram",
        caption="[dev] Stripe local proof — safe to delete",
        script_text="dev stripe proof",
        status="draft",
        views=0,
        likes=0,
        comments=0,
        ready_for_ads=False,
    )
    session.add(item)
    session.flush()
    revenue_loop_attribution_service.record_generation_cost_if_absent(session, cid)

    post = RLContentPost(id=pid, content_id=cid)
    session.add(post)
    session.flush()
    item.content_post_id = pid
    item.video_url = "https://cdn.creator-ops.local/dev/stripe-proof.mp4"
    item.bitly_link = None
    item.status = "posted"
    session.flush()
    revenue_loop_attribution_service.record_posting_cost_if_absent(session, cid, pid)
    session.flush()
    return cid, pid

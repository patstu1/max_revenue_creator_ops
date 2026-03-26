"""One-off: create posted content + rl_content_post for E2E API proof (no Bitly/OpenAI)."""
from __future__ import annotations

import sys
import uuid

from sqlalchemy import select

from app.database import SyncSessionLocal
from app.models.offer import Offer
from app.models.revenue_loop import ContentItem, RLContentPost
from app.services import revenue_loop_attribution_service

if __name__ == "__main__":
    cid = uuid.uuid4()
    pid = uuid.uuid4()
    with SyncSessionLocal() as session:
        offer = session.execute(select(Offer).limit(1)).scalar_one_or_none()
        offer_id = offer.id if offer else None

        item = ContentItem(
            id=cid,
            platform="instagram",
            caption="e2e proof caption",
            script_text="e2e script",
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
        item.video_url = "https://cdn.creator-ops.local/sim/e2e.mp4"
        item.bitly_link = "https://bit.ly/e2e-proof-placeholder"
        item.status = "posted"
        session.flush()
        revenue_loop_attribution_service.record_posting_cost_if_absent(session, cid, pid)
        session.commit()

    print(str(cid))
    print(str(pid))
    print(str(offer_id) if offer_id else "")

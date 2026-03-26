"""
E2E proof for host + Docker: prints shell-exported IDs, then use e2e_revenue_loop_proof_host.sh
Or run standalone: POSTGRES_HOST=127.0.0.1 python scripts/e2e_revenue_loop_proof_host.py
"""
from __future__ import annotations

import json
import os
import uuid

from sqlalchemy import select, text

from app.database import SyncSessionLocal
from app.models.offer import Offer
from app.models.revenue_loop import ContentItem, RLContentPost
from app.services import analytics_service, decision_service, revenue_loop_attribution_service


def setup_and_run_pipeline() -> dict:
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

    return {"content_id": str(cid), "post_id": str(pid), "offer_id": str(offer_id) if offer_id else ""}


def run_celery_equivalent() -> dict:
    with SyncSessionLocal() as session:
        m = analytics_service.update_metrics_for_all_posted(session)
        ev = decision_service.evaluate_all_content(session)
        pr = decision_service.promote_winners(session)
        session.commit()
    return {"update_metrics": m, "evaluate": ev, "promote": pr}


def fetch_decision(content_id: str) -> dict | None:
    with SyncSessionLocal() as session:
        row = session.execute(
            text(
                "SELECT decision_type, reason FROM decisions WHERE content_id = :c ORDER BY created_at DESC LIMIT 1"
            ),
            {"c": content_id},
        ).fetchone()
    if not row:
        return None
    return {"decision_type": row[0], "reason": row[1]}


def fetch_db_snapshot(content_id: str, post_id: str) -> dict:
    with SyncSessionLocal() as session:
        ci = session.execute(
            text("SELECT * FROM content_items WHERE id = :c"), {"c": content_id}
        ).mappings().fetchone()
        cp = session.execute(
            text("SELECT * FROM rl_content_posts WHERE id = :p"), {"p": post_id}
        ).mappings().fetchone()
        clicks = session.execute(
            text("SELECT * FROM rl_clicks WHERE content_id = :c ORDER BY clicked_at"), {"c": content_id}
        ).mappings().all()
        convs = session.execute(
            text("SELECT * FROM rl_conversions WHERE content_id = :c"), {"c": content_id}
        ).mappings().all()
        revs = session.execute(
            text("SELECT * FROM rl_revenue_events WHERE content_id = :c"), {"c": content_id}
        ).mappings().all()
        costs = session.execute(
            text("SELECT * FROM rl_cost_events WHERE content_id = :c ORDER BY created_at"), {"c": content_id}
        ).mappings().all()

        def ser(m):
            if m is None:
                return None
            d = dict(m)
            for k, v in list(d.items()):
                if hasattr(v, "hex"):
                    d[k] = str(v)
                elif hasattr(v, "isoformat"):
                    d[k] = v.isoformat() if v else None
            return d

        return {
            "content_items": ser(ci),
            "rl_content_posts": ser(cp),
            "rl_clicks": [ser(x) for x in clicks],
            "rl_conversions": [ser(x) for x in convs],
            "rl_revenue_events": [ser(x) for x in revs],
            "rl_cost_events": [ser(x) for x in costs],
        }


if __name__ == "__main__":
    os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
    ids = setup_and_run_pipeline()
    print(json.dumps({"step": "setup_only", **ids}))

"""
End-to-end proof using TestClient (same handlers as HTTP, no live socket).
Run: cd backend && python scripts/e2e_revenue_loop_proof.py
"""
from __future__ import annotations

import json
import sys
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import SyncSessionLocal
from app.main import app
from app.services import analytics_service, decision_service


def main() -> None:
    cid = uuid.uuid4()
    pid = uuid.uuid4()

    from sqlalchemy import select

    from app.models.offer import Offer
    from app.models.revenue_loop import ContentItem, RLContentPost
    from app.services import revenue_loop_attribution_service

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

    out: dict = {"ids": {"content_id": str(cid), "post_id": str(pid), "offer_id": str(offer_id) if offer_id else None}}

    client = TestClient(app)

    out["api_calls"] = []

    r = client.post(
        "/api/auth/login",
        json={"email": "owner@creatorops.local", "password": "owner1234!"},
    )
    out["api_calls"].append(
        {
            "method": "POST",
            "path": "/api/auth/login",
            "json_body": {"email": "owner@creatorops.local", "password": "owner1234!"},
        }
    )
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}

    url = f"/api/automation/track/redirect/{cid}/{pid}"
    r2 = client.get(url, follow_redirects=False)
    out["api_calls"].append({"method": "GET", "path": url})
    out["http_responses"] = {
        "login": {"status_code": r.status_code, "body": {"access_token": token[:24] + "…"}},
        "track_redirect": {"status_code": r2.status_code, "location": r2.headers.get("location")},
    }

    conv_body = {
        "idempotency_key": f"e2e-proof-conv-{cid.hex[:8]}",
        "content_id": str(cid),
        "post_id": str(pid),
        "offer_id": str(offer_id) if offer_id else None,
    }
    r3 = client.post("/api/automation/webhooks/conversion", json=conv_body)
    out["api_calls"].append({"method": "POST", "path": "/api/automation/webhooks/conversion", "json_body": conv_body})
    out["http_responses"]["webhook_conversion"] = {"status_code": r3.status_code, "body": r3.json()}

    rev_body = {
        "idempotency_key": f"e2e-proof-rev-{cid.hex[:8]}",
        "content_id": str(cid),
        "post_id": str(pid),
        "offer_id": str(offer_id) if offer_id else None,
        "amount_cents": 10000,
        "currency": "USD",
    }
    r4 = client.post("/api/automation/webhooks/revenue", json=rev_body)
    out["api_calls"].append({"method": "POST", "path": "/api/automation/webhooks/revenue", "json_body": rev_body})
    out["http_responses"]["webhook_revenue"] = {"status_code": r4.status_code, "body": r4.json()}

    with SyncSessionLocal() as session:
        out["celery_equivalent"] = {
            "revenue_loop.update_metrics": analytics_service.update_metrics_for_all_posted(session),
            "revenue_loop.evaluate_all_content": decision_service.evaluate_all_content(session),
            "revenue_loop.promote_winners": decision_service.promote_winners(session),
        }
        session.commit()

    row = None
    with SyncSessionLocal() as session:
        row = session.execute(
            text(
                "SELECT decision_type, reason FROM decisions WHERE content_id = :c ORDER BY created_at DESC LIMIT 1"
            ),
            {"c": str(cid)},
        ).fetchone()
    out["latest_decision"] = {"decision_type": row[0], "reason": row[1]} if row else None

    r5 = client.get("/api/automation/profit-summary", headers=auth)
    out["api_calls"].append({"method": "GET", "path": "/api/automation/profit-summary", "headers": "Authorization: Bearer <token>"})
    out["http_responses"]["profit_summary"] = {"status_code": r5.status_code, "body": r5.json()}

    r6 = client.get("/api/automation/winners", headers=auth)
    out["api_calls"].append({"method": "GET", "path": "/api/automation/winners", "headers": "Authorization: Bearer <token>"})
    out["http_responses"]["winners"] = {"status_code": r6.status_code, "body": r6.json()}

    r7 = client.get("/api/automation/revenue-winners", headers=auth)
    out["api_calls"].append({"method": "GET", "path": "/api/automation/revenue-winners", "headers": "Authorization: Bearer <token>"})
    out["http_responses"]["revenue_winners"] = {"status_code": r7.status_code, "body": r7.json()}

    with SyncSessionLocal() as session:
        ci = session.execute(text("SELECT * FROM content_items WHERE id = :c"), {"c": str(cid)}).mappings().fetchone()
        cp = session.execute(text("SELECT * FROM rl_content_posts WHERE id = :p"), {"p": str(pid)}).mappings().fetchone()
        clicks = session.execute(
            text("SELECT * FROM rl_clicks WHERE content_id = :c ORDER BY clicked_at"), {"c": str(cid)}
        ).mappings().all()
        convs = session.execute(text("SELECT * FROM rl_conversions WHERE content_id = :c"), {"c": str(cid)}).mappings().all()
        revs = session.execute(text("SELECT * FROM rl_revenue_events WHERE content_id = :c"), {"c": str(cid)}).mappings().all()
        costs = session.execute(
            text("SELECT * FROM rl_cost_events WHERE content_id = :c ORDER BY created_at"), {"c": str(cid)}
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

        out["db_rows"] = {
            "content_items": ser(ci),
            "rl_content_posts": ser(cp),
            "rl_clicks": [ser(x) for x in clicks],
            "rl_conversions": [ser(x) for x in convs],
            "rl_revenue_events": [ser(x) for x in revs],
            "rl_cost_events": [ser(x) for x in costs],
        }

    print(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    main()

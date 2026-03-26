#!/usr/bin/env bash
# Run from repo root: bash backend/scripts/e2e_revenue_loop_proof.sh
# Requires: docker compose api + postgres up; API on localhost:8000
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
BASE="${E2E_API_BASE:-http://127.0.0.1:8000}"

IDS_JSON="$(docker compose exec -T api python -c "
import json, uuid
from sqlalchemy import select
from app.database import SyncSessionLocal
from app.models.offer import Offer
from app.models.revenue_loop import ContentItem, RLContentPost
from app.services import revenue_loop_attribution_service

cid, pid = uuid.uuid4(), uuid.uuid4()
with SyncSessionLocal() as session:
    offer = session.execute(select(Offer).limit(1)).scalar_one_or_none()
    offer_id = str(offer.id) if offer else ''
    item = ContentItem(
        id=cid, platform='instagram', caption='e2e proof caption', script_text='e2e script',
        status='draft', views=0, likes=0, comments=0, ready_for_ads=False,
    )
    session.add(item)
    session.flush()
    revenue_loop_attribution_service.record_generation_cost_if_absent(session, cid)
    post = RLContentPost(id=pid, content_id=cid)
    session.add(post)
    session.flush()
    item.content_post_id = pid
    item.video_url = 'https://cdn.creator-ops.local/sim/e2e.mp4'
    item.bitly_link = 'https://bit.ly/e2e-proof-placeholder'
    item.status = 'posted'
    session.flush()
    revenue_loop_attribution_service.record_posting_cost_if_absent(session, cid, pid)
    session.commit()
print(json.dumps({'content_id': str(cid), 'post_id': str(pid), 'offer_id': offer_id}))
")"

CID="$(echo "$IDS_JSON" | python3 -c "import sys,json; print(json.load(sys.stdin)['content_id'])")"
PID="$(echo "$IDS_JSON" | python3 -c "import sys,json; print(json.load(sys.stdin)['post_id'])")"
OFFER="$(echo "$IDS_JSON" | python3 -c "import sys,json; print(json.load(sys.stdin).get('offer_id') or '')")"

echo "=== IDs ==="
echo "CONTENT_ID=$CID"
echo "POST_ID=$PID"
echo "OFFER_ID=$OFFER"

echo ""
echo "=== 1) POST /api/auth/login ==="
TOKEN="$(curl -sS --max-time 30 -X POST "$BASE/api/auth/login" \
  -H 'Content-Type: application/json' \
  -d '{"email":"owner@creatorops.local","password":"owner1234!"}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")"
echo "(token length ${#TOKEN})"

echo ""
echo "=== 2) GET /api/automation/track/redirect/{content_id}/{post_id} ==="
curl -sS -o /dev/null -w "HTTP %{http_code}\n" \
  "$BASE/api/automation/track/redirect/$CID/$PID"

echo ""
echo "=== 3) POST /api/automation/webhooks/conversion ==="
CONV_JSON="$(python3 << PY
import json
body = {
    "idempotency_key": "e2e-conv-${CID:0:8}",
    "content_id": "$CID",
    "post_id": "$PID",
}
off = "$OFFER".strip()
if off:
    body["offer_id"] = off
print(json.dumps(body))
PY
)"
curl -sS "$BASE/api/automation/webhooks/conversion" \
  -H 'Content-Type: application/json' \
  -d "$CONV_JSON"
echo ""

echo ""
echo "=== 4) POST /api/automation/webhooks/revenue ==="
REV_JSON="$(python3 << PY
import json
body = {
    "idempotency_key": "e2e-rev-${CID:0:8}",
    "content_id": "$CID",
    "post_id": "$PID",
    "amount_cents": 10000,
    "currency": "USD",
}
off = "$OFFER".strip()
if off:
    body["offer_id"] = off
print(json.dumps(body))
PY
)"
curl -sS "$BASE/api/automation/webhooks/revenue" \
  -H 'Content-Type: application/json' \
  -d "$REV_JSON"
echo ""

echo ""
echo "=== 5) Celery-equivalent (sync session) ==="
docker compose exec -T api python -c "
from app.database import SyncSessionLocal
from app.services import analytics_service, decision_service
with SyncSessionLocal() as s:
    print('update_metrics', analytics_service.update_metrics_for_all_posted(s))
    print('evaluate', decision_service.evaluate_all_content(s))
    print('promote', decision_service.promote_winners(s))
    s.commit()
"

echo ""
echo "=== 6) GET /api/automation/profit-summary ==="
curl -sS "$BASE/api/automation/profit-summary" -H "Authorization: Bearer $TOKEN"
echo ""

echo ""
echo "=== 7) GET /api/automation/winners ==="
curl -sS "$BASE/api/automation/winners" -H "Authorization: Bearer $TOKEN"
echo ""

echo ""
echo "=== 8) GET /api/automation/revenue-winners ==="
curl -sS "$BASE/api/automation/revenue-winners" -H "Authorization: Bearer $TOKEN"
echo ""

echo ""
echo "=== 9) Latest decision row ==="
docker compose exec -T api python -c "
from sqlalchemy import text
from app.database import SyncSessionLocal
cid='$CID'
with SyncSessionLocal() as s:
    r = s.execute(text('SELECT decision_type, reason FROM decisions WHERE content_id = :c ORDER BY created_at DESC LIMIT 1'), {'c': cid}).fetchone()
    print('decision_type:', r[0] if r else None)
    print('reason:', r[1] if r else None)
"

echo ""
echo "=== 10) DB rows (JSON) ==="
docker compose exec -T api python -c "
import json
from sqlalchemy import text
from app.database import SyncSessionLocal

def ser(m):
    if m is None: return None
    d = dict(m)
    for k, v in list(d.items()):
        if hasattr(v, 'hex'): d[k] = str(v)
        elif hasattr(v, 'isoformat'): d[k] = v.isoformat() if v else None
    return d

cid, pid = '$CID', '$PID'
with SyncSessionLocal() as s:
    ci = s.execute(text('SELECT * FROM content_items WHERE id = :c'), {'c': cid}).mappings().fetchone()
    cp = s.execute(text('SELECT * FROM rl_content_posts WHERE id = :p'), {'p': pid}).mappings().fetchone()
    clicks = s.execute(text('SELECT * FROM rl_clicks WHERE content_id = :c ORDER BY clicked_at'), {'c': cid}).mappings().all()
    convs = s.execute(text('SELECT * FROM rl_conversions WHERE content_id = :c'), {'c': cid}).mappings().all()
    revs = s.execute(text('SELECT * FROM rl_revenue_events WHERE content_id = :c'), {'c': cid}).mappings().all()
    costs = s.execute(text('SELECT * FROM rl_cost_events WHERE content_id = :c ORDER BY created_at'), {'c': cid}).mappings().all()
out = {
    'content_items': ser(ci),
    'rl_content_posts': ser(cp),
    'rl_clicks': [ser(x) for x in clicks],
    'rl_conversions': [ser(x) for x in convs],
    'rl_revenue_events': [ser(x) for x in revs],
    'rl_cost_events': [ser(x) for x in costs],
}
print(json.dumps(out, indent=2))
"

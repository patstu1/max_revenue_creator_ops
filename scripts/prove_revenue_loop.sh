#!/usr/bin/env bash
# End-to-end local proof: health → Stripe status → login → dev checkout URL.
# For automatic webhook wiring use: make stripe-proof (orchestrator + this script).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

BASE="${PUBLIC_API_BASE_URL:-http://127.0.0.1:8000}"
EMAIL="${STRIPE_PROOF_OWNER_EMAIL:-owner@creatorops.local}"
PASS="${STRIPE_PROOF_OWNER_PASSWORD:-owner1234!}"
AMOUNT="${STRIPE_PROOF_AMOUNT_CENTS:-1000}"

echo "=== Revenue loop + Stripe proof ==="
echo "API: $BASE"
echo ""

echo "0) Preflight (.env + API; use make stripe-proof for listener + whsec)"
python3 "$ROOT/scripts/stripe_preflight.py" || exit 1
echo ""

echo "1) Health"
curl -sfS --max-time 5 "$BASE/health" | python3 -m json.tool || { echo "✗ API not up — run: make up"; exit 1; }
echo ""

echo "2) Ready (DB + Redis)"
curl -sfS --max-time 10 "$BASE/ready" | python3 -m json.tool || true
echo ""

echo "3) Stripe status (no secrets)"
STATUS_JSON=$(curl -sfS --max-time 5 "$BASE/api/automation/debug/stripe-status") || { echo "✗ stripe-status failed"; exit 1; }
echo "$STATUS_JSON" | python3 -m json.tool

SK_OK=$(echo "$STATUS_JSON" | python3 -c "import sys,json; print(str(json.load(sys.stdin).get('stripe_secret_loaded')).lower())")
WH_OK=$(echo "$STATUS_JSON" | python3 -c "import sys,json; print(str(json.load(sys.stdin).get('stripe_webhook_secret_loaded')).lower())")
DEV_OK=$(echo "$STATUS_JSON" | python3 -c "import sys,json; print(str(json.load(sys.stdin).get('automation_dev_routes_enabled')).lower())")
LP_OK=$(echo "$STATUS_JSON" | python3 -c "import sys,json; print(str(json.load(sys.stdin).get('local_proof_ready')).lower())")

if [[ "$SK_OK" != "true" ]]; then
  echo "✗ STRIPE_SECRET_KEY not loaded — add to .env and restart api"
  exit 1
fi
if [[ "$DEV_OK" != "true" ]]; then
  echo "✗ Dev routes off — set AUTOMATION_DEV_ROUTES_ENABLED=true or DEBUG=true in .env, restart api"
  exit 1
fi
if [[ "$WH_OK" != "true" ]]; then
  echo "✗ STRIPE_WEBHOOK_SECRET not loaded — run: make stripe-proof"
  echo "  (starts Docker stripe-listener and syncs whsec into .env)"
  exit 1
fi
if [[ "$LP_OK" != "true" ]]; then
  echo "⚠ local_proof_ready is false — check stripe-status fields above"
fi

echo "4) Login ($EMAIL)"
TOKEN=$(curl -sfS --max-time 15 -X POST "$BASE/api/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASS\"}" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])") || {
  echo "✗ Login failed — check seed (make seed) or STRIPE_PROOF_OWNER_EMAIL / STRIPE_PROOF_OWNER_PASSWORD"
  exit 1
}
echo "✓ token ok (${#TOKEN} chars)"
echo ""

echo "5) Dev test checkout (creates content + post + Stripe session)"
OUT=$(curl -sfS --max-time 60 -X POST \
  "$BASE/api/automation/dev/create-test-checkout?amount_cents=$AMOUNT" \
  -H "Authorization: Bearer $TOKEN") || {
  echo "✗ create-test-checkout failed (404 = dev routes off; 503 = Stripe key)"
  exit 1
}
echo "$OUT" | python3 -m json.tool

URL=$(echo "$OUT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('checkout_url',''))")
CID=$(echo "$OUT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('content_id',''))")

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "SUCCESS AFTER PAYMENT:"
echo "  • Stripe CLI listener logs show checkout.session.completed forwarded"
echo "  • Table rl_conversions has row idempotency_key stripe:conv:pi_... or stripe:conv:cs_..."
echo "  • Table rl_revenue_events has stripe:rev:..."
echo "  • content_items.revenue_cents increases for content_id below"
echo "  • GET /api/automation/profit-summary (auth) totals increase"
echo "  • GET /api/automation/revenue-winners lists this content if profit > 0"
echo ""
echo "OPEN CHECKOUT (test card 4242 4242 4242 4242):"
echo "$URL"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "After paying, run:"
echo "  curl -sS '$BASE/api/automation/profit-summary' -H \"Authorization: Bearer $TOKEN\" | python3 -m json.tool"
echo "  curl -sS '$BASE/api/automation/revenue-winners' -H \"Authorization: Bearer $TOKEN\" | python3 -m json.tool"
echo ""
echo "DB snapshot:"
echo "  docker compose exec -T postgres psql -U creator_ops -d creator_ops -c \"SELECT idempotency_key, amount_cents FROM rl_revenue_events WHERE content_id='$CID' ORDER BY created_at DESC;\""
echo ""
echo "content_id: $CID"

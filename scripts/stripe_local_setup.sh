#!/usr/bin/env bash
# Local Stripe wiring check (repo root). Host Stripe CLI is optional — default path uses Docker listener.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "=== Creator Ops — Stripe local setup check ==="
echo ""

if command -v stripe >/dev/null 2>&1; then
  echo "✓ stripe CLI (optional): $(stripe --version 2>/dev/null || echo ok)"
else
  echo "ℹ stripe CLI not installed — optional. Default: Docker listener (make stripe-proof / make stripe-listen)."
fi
echo ""

if [[ ! -f .env ]]; then
  echo "✗ No .env — run: make setup   or   cp .env.example .env"
  exit 1
fi
echo "✓ .env exists"

missing=0
if ! grep -qE '^STRIPE_SECRET_KEY=.+[^[:space:]]' .env 2>/dev/null; then
  echo "✗ STRIPE_SECRET_KEY empty — add test key from https://dashboard.stripe.com/test/apikeys"
  missing=1
else
  echo "✓ STRIPE_SECRET_KEY set"
fi

if ! grep -qE '^STRIPE_WEBHOOK_SECRET=.+[^[:space:]]' .env 2>/dev/null; then
  echo "⚠ STRIPE_WEBHOOK_SECRET empty — run once:  make stripe-proof"
  echo "    (starts Docker stripe-listener and syncs whsec into .env)"
else
  echo "✓ STRIPE_WEBHOOK_SECRET set"
fi

if ! grep -qE '^AUTOMATION_DEV_ROUTES_ENABLED=true' .env 2>/dev/null && ! grep -qE '^DEBUG=true' .env 2>/dev/null; then
  echo "⚠ AUTOMATION_DEV_ROUTES_ENABLED is not true — add to .env:"
  echo "    AUTOMATION_DEV_ROUTES_ENABLED=true"
  echo "  (or set DEBUG=true)"
else
  echo "✓ Dev automation routes enabled"
fi

echo ""
echo "Suggested .env lines:"
echo "  STRIPE_SECRET_KEY=sk_test_..."
echo "  STRIPE_WEBHOOK_SECRET=whsec_...   # auto-filled by: make stripe-proof"
echo "  AUTOMATION_DEV_ROUTES_ENABLED=true"
echo "  PUBLIC_API_BASE_URL=http://localhost:8000"
echo ""

if [[ "$missing" -eq 1 ]]; then
  exit 1
fi

BASE="${PUBLIC_API_BASE_URL:-http://127.0.0.1:8000}"
if curl -sS --max-time 3 "$BASE/health" >/dev/null 2>&1; then
  echo "=== API stripe-status ==="
  curl -sS "$BASE/api/automation/debug/stripe-status" | python3 -m json.tool 2>/dev/null || curl -sS "$BASE/api/automation/debug/stripe-status"
else
  echo "API not reachable at $BASE — start stack: make up"
fi

echo ""
echo "Next:  make stripe-proof   (Docker listener + checkout URL)"
echo "   or: make stripe-listen  (listener logs only, foreground)"

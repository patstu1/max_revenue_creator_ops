#!/usr/bin/env bash
# Full local Stripe proof: preflight → Docker stripe-listener → whsec sync → checkout URL.
# You need a real STRIPE_SECRET_KEY in .env (not a placeholder) and: make up
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "=== Stripe proof orchestrator (preflight + Docker listener + .env sync + checkout URL) ==="
echo ""

if [[ -z "$(docker compose ps -q api 2>/dev/null)" ]]; then
  echo "✗ API container not running. Run: make up"
  exit 1
fi

echo "0) Preflight (.env + API + dev routes)"
python3 "$ROOT/scripts/stripe_preflight.py" || exit 1
echo ""

_listener_fatal_logs() {
  docker compose logs stripe-listener 2>&1 | tail -200
}

_listener_has_auth_failure() {
  docker compose logs stripe-listener 2>&1 | grep -qiE \
    'too short|invalid api key|authentication failed|api key provided is invalid|you did not provide|no such|unauthorized'
}

echo "1) Starting / refreshing stripe-listener (compose profile: stripe)..."
docker compose --profile stripe up -d --force-recreate stripe-listener

echo "2) Waiting for Stripe listener (auth + whsec)..."
WHSEC=""
for i in $(seq 1 45); do
  if _listener_has_auth_failure; then
    echo "✗ stripe-listener failed Stripe authentication. Logs:"
    _listener_fatal_logs
    echo ""
    echo "Fix: set a full sk_test_... secret key in .env (Dashboard → Developers → API keys)."
    echo "     docker-compose maps: stripe-listener env STRIPE_API_KEY ← host STRIPE_SECRET_KEY"
    exit 1
  fi
  WHSEC=$(docker compose logs stripe-listener 2>&1 | grep -oE 'whsec_[A-Za-z0-9]+' | tail -1 || true)
  if [[ -n "$WHSEC" ]]; then
    break
  fi
  sleep 1
done

if [[ -z "$WHSEC" ]]; then
  if _listener_has_auth_failure; then
    echo "✗ stripe-listener authentication failure. Logs:"
    _listener_fatal_logs
  else
    echo "✗ Could not find whsec_ in stripe-listener logs (listener unhealthy). Logs:"
    docker compose --profile stripe logs stripe-listener --tail 80
  fi
  exit 1
fi
echo "   Listener healthy; signing secret captured (not printing full value)."

CUR=""
if grep -qE '^STRIPE_WEBHOOK_SECRET=' .env 2>/dev/null; then
  CUR=$(grep -E '^STRIPE_WEBHOOK_SECRET=' .env | head -1 | cut -d= -f2- | tr -d '\r' || true)
fi

if [[ "$CUR" != "$WHSEC" ]]; then
  echo "3) Syncing STRIPE_WEBHOOK_SECRET into .env (backup created) and restarting api..."
  cp .env ".env.bak-whsec-$(date +%s)"
  grep -v '^STRIPE_WEBHOOK_SECRET=' .env > ".env.tmp.$$"
  echo "STRIPE_WEBHOOK_SECRET=$WHSEC" >> ".env.tmp.$$"
  mv ".env.tmp.$$" .env
  docker compose restart api
  echo "   Waiting for API..."
  for _ in $(seq 1 60); do
    if curl -sfS --max-time 2 http://127.0.0.1:8000/health >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
  python3 "$ROOT/scripts/stripe_preflight.py" --require-api-webhook-secret || {
    echo "✗ Preflight failed after API restart (check STRIPE_WEBHOOK_SECRET / API env)"
    exit 1
  }
else
  echo "3) STRIPE_WEBHOOK_SECRET already matches listener — skipping .env edit / restart."
fi

echo ""
echo "4) Running proof script (login → dev checkout URL)..."
echo ""
exec bash "$ROOT/scripts/prove_revenue_loop.sh"

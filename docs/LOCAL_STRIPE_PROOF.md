# Local Stripe proof (verified revenue loop)

Goal: one real test payment updates `rl_conversions`, `rl_revenue_events`, `content_items.revenue_cents`, and profit-aware winner logic—without hunting UUIDs or hand-wiring webhooks.

## Prerequisites

1. **Docker** running; repo cloned.
2. **Stripe account** (test mode) and a **secret key** in `.env`.

You do **not** need the Stripe CLI on your Mac for the default path: forwarding runs in Docker (`stripe-listener` service).

## One-time `.env` setup

1. `make sync-env` (if you need keys from `.env.example`).
2. Add at least:

```env
STRIPE_SECRET_KEY=sk_test_...
AUTOMATION_DEV_ROUTES_ENABLED=true
PUBLIC_API_BASE_URL=http://localhost:8000
```

Leave `STRIPE_WEBHOOK_SECRET` empty until you run **`make stripe-proof`** once—the orchestrator starts the Docker listener, reads `whsec_...` from its logs, writes it into `.env`, and restarts `api`.

3. Start stack: `make up` (wait until API is healthy).

4. Optional sanity check: `make stripe-setup` (verifies `.env`; host Stripe CLI is optional).

## One-command proof (recommended)

```bash
make stripe-proof
```

This runs `scripts/stripe_proof_orchestrator.sh`, which:

1. Confirms the `api` container is running.
2. Starts/refreshes **`stripe-listener`** (`docker compose --profile stripe`).
3. Extracts the current **`whsec_...`** from listener logs and syncs **`STRIPE_WEBHOOK_SECRET`** in `.env` (with a backup), then **`docker compose restart api`** if the secret changed.
4. Runs `scripts/prove_revenue_loop.sh`: `/health`, `/ready`, `GET /api/automation/debug/stripe-status`, owner login, `POST /api/automation/dev/create-test-checkout`, prints **checkout URL**.

Open that URL; pay with test card **4242 4242 4242 4242** (any future expiry, any CVC).

### Follow listener logs (optional)

```bash
docker compose --profile stripe logs -f stripe-listener
```

You should see `checkout.session.completed` forwarded to the API.

## Stripe listener only (foreground)

```bash
make stripe-listen
```

Runs `docker compose --profile stripe up stripe-listener` (attached logs). Uses **`STRIPE_SECRET_KEY`** from `.env`. For automatic `whsec` sync, prefer **`make stripe-proof`**.

## What success looks like

1. **Listener logs**: `checkout.session.completed` → forward to `http://api:8000/api/automation/webhooks/stripe`.
2. **`GET /api/automation/debug/stripe-status`**: `local_proof_ready: true` after orchestrator run.
3. **DB** (optional):

```bash
docker compose exec -T postgres psql -U creator_ops -d creator_ops -c \
  "SELECT idempotency_key, amount_cents, external_txn_id FROM rl_revenue_events ORDER BY created_at DESC LIMIT 5;"
```

4. **API** (authenticated):

```bash
curl -sS http://127.0.0.1:8000/api/automation/profit-summary -H "Authorization: Bearer $TOKEN"
curl -sS http://127.0.0.1:8000/api/automation/revenue-winners -H "Authorization: Bearer $TOKEN"
```

`profit-summary` totals should move; new content can show under `revenue-winners` when profit is positive.

## Debug endpoint (no secrets)

`GET /api/automation/debug/stripe-status` returns:

- `stripe_secret_loaded`, `stripe_webhook_secret_loaded`
- `webhook_url_expected` / `automation_stripe_webhook_url`
- `automation_dev_routes_enabled`
- `local_proof_ready` (all of the above ready for dev checkout + webhooks)
- `stripe_listener_docker_hint`, `stripe_cli_forward_hint` (host CLI fallback)

`make stripe-status` curls the same JSON.

## Alternative: checkout without HTTP dev route

```bash
docker compose exec -T api python scripts/create_test_checkout.py
```

Still requires webhook forwarding + matching `STRIPE_WEBHOOK_SECRET` (use **`make stripe-proof`**).

## Host Stripe CLI (optional)

If you prefer `stripe listen` on the host instead of Docker, install the CLI and use the URL from `stripe_cli_forward_hint` in `stripe-status`. You must still copy `whsec_...` into `.env` and restart `api`.

## Common failures

| Symptom | Fix |
|--------|-----|
| `404` on `/dev/create-test-checkout` | `AUTOMATION_DEV_ROUTES_ENABLED=true` or `DEBUG=true`, restart API |
| `503` on checkout | Set `STRIPE_SECRET_KEY`, restart API |
| Payment succeeds but no DB rows | Run **`make stripe-proof`** again (listener recreated → new `whsec`); orchestrator syncs `.env` |
| Orchestrator cannot find `whsec_` | `docker compose --profile stripe logs stripe-listener`; ensure key is `sk_test_...` and Stripe reachable |
| Login fails in proof script | `make seed`; or `STRIPE_PROOF_OWNER_EMAIL` / `STRIPE_PROOF_OWNER_PASSWORD` |

## Makefile reference

| Target | Purpose |
|--------|---------|
| `make stripe-proof` | Docker listener + sync `whsec` + proof script + checkout URL |
| `make stripe-listen` | Foreground Docker `stripe-listener` only |
| `make stripe-setup` | `.env` checks + optional host CLI + `stripe-status` |
| `make stripe-status` | Pretty-print `debug/stripe-status` |
| `make stripe-test` | Alias of `stripe-proof` |

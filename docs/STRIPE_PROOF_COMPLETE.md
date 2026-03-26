# Stripe local proof — frozen baseline (`stripe-proof-complete`)

## Exact command

From repo root, with Docker running and a valid `sk_test_...` in `.env` (and dev routes enabled):

```bash
make stripe-proof
```

Prerequisites: `make up` (or `docker compose up --build -d`) so `api`, `postgres`, `redis` are healthy and `migrate` has exited `0`.

## Exact expected outputs

1. **Preflight** prints `✓ Stripe preflight OK` and key length (not the secret value).
2. **Stripe listener** starts; orchestrator captures `whsec_...` and syncs `STRIPE_WEBHOOK_SECRET` in `.env` if it changed, then restarts `api` when needed.
3. **Health** JSON: `{"status":"ok"}` (and usually `ready` with `database` / `redis` `ok`).
4. **`GET /api/automation/debug/stripe-status`** JSON includes `"local_proof_ready": true`, `"stripe_secret_loaded": true`, `"stripe_webhook_secret_loaded": true`, `"automation_dev_routes_enabled": true`.
5. **Dev checkout** JSON includes `content_id`, `post_id`, `checkout_url` (hosted Stripe URL), `checkout_session_id`.
6. **Printed block** ends with `OPEN CHECKOUT` and the same `checkout_url`.

After you **complete payment** in the browser (test card `4242 4242 4242 4242`) **or** after a correctly signed `checkout.session.completed` is delivered to `POST /api/automation/webhooks/stripe` with matching metadata and `STRIPE_WEBHOOK_SECRET`:

7. **`docker compose --profile stripe logs stripe-listener`** shows `Ready!` with a signing secret and lines like `--> checkout.session.completed` / `<-- [200] POST http://api:8000/api/automation/webhooks/stripe`.
8. **Postgres** — new rows for the proof `content_id`:
   - `rl_conversions.idempotency_key` like `stripe:conv:pi_...` or `stripe:conv:cs_...`
   - `rl_revenue_events.idempotency_key` like `stripe:rev:pi_...` or `stripe:rev:cs_...`, `amount_cents` matching the session.
9. **API** (owner/admin JWT):
   - `GET /api/automation/profit-summary` — `totals.total_revenue_cents` (and profit) reflect the new revenue.
   - `GET /api/automation/revenue-winners` — includes the proof content when profit rules pass.

## Exact success criteria

- [ ] `make stripe-proof` exits `0`.
- [ ] A real Stripe **Checkout Session** is created (`checkout_session_id` and `checkout_url` in the JSON).
- [ ] Webhook path is verified: listener **authenticated** (`Ready!` + `whsec_` in logs) and at least one event **forwarded** to the API with **HTTP 200** (e.g. `checkout.session.completed` or related payment events).
- [ ] **Database**: at least one new `rl_conversions` and `rl_revenue_events` row for the proof content, with `stripe:conv:` / `stripe:rev:` idempotency keys.
- [ ] **API**: `profit-summary` and `revenue-winners` reflect the new Stripe-backed revenue for that content (winner row when profit thresholds are met).

If preflight fails (short or placeholder `STRIPE_SECRET_KEY`, API down, or dev routes off), the orchestrator **must not** pretend success — fix `.env` and stack first.

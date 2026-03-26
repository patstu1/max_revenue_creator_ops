# Revenue loop (signal → audit → execution)

This codebase separates **measurement and orchestration** from **execution** (Celery, posting, ads).

## Central snapshot (orchestrator)

- **Service:** `app.services.revenue_orchestrator.run_revenue_cycle`
- **Task:** Celery `revenue.orchestrator_cycle` (Beat: every **10 minutes**)
- **Feature flag:** `revenue_orchestrator` (default **on** via `feature.revenue_orchestrator` in settings)
- **Output:** `audit_logs` row with `action=revenue_orchestrator_cycle` and `details` JSON:
  - `revenue_sum_7d` — sum of `revenue_events.amount` over 7 days
  - `trend_items_24h` — count of `trend_items` with `discovered_at` in last 24h
  - `active_accounts` — accounts with `is_active = true`

The orchestrator does **not** publish posts or change offers; it creates a **single audit trail** so you can correlate automation and revenue in one place.

## Execution layer (unchanged)

Downstream jobs remain scheduled in `app/celery_app.py`: trend ingestion, distribution, offer rotation, optimization, revenue dashboards, etc. Enable them with **Dashboard → Settings → Features** and provider credentials.

## Definition of done (operational)

1. `GET /api/ready` returns `database` and `redis` ok.
2. Celery worker + Beat running; scheduler entries include `revenue-orchestrator-every-10m`.
3. After 10+ minutes, `audit_logs` contains `revenue_orchestrator_cycle` entries.

## Revenue disclaimer

**This software does not generate revenue by itself.** Gross revenue depends on audience, offers, compliance, and paid traffic. The loop above only **measures and records** what your stack already ingests.

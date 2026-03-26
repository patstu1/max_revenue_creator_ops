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

## Revenue-loop avatar video pipeline (warmup + shorts)

To generate real avatar shorts (HeyGen with Synthesia fallback) for revenue-loop `ContentItem` drafts:

- Enable feature flag: `avatar_engine`
- Configure providers in dashboard:
  - `provider.avatar.*` (primary provider + key + fallback settings)
  - `provider.synthesia.*` (fallback key)

Celery will automatically:

- enqueue render jobs for draft `content_items` that lack `video_url`
- poll provider status (existing `tasks.poll_avatar_render_jobs`)
- attach completed `raw_provider_url` back onto `content_items.video_url`

Linkage is stored in:

- `content_items.machine_meta.avatar_render_job_id`
- `avatar_render_jobs.logs_json.content_item_id`

Once `video_url` is present, Buffer publishing can use it as `media_url`.

## Publisher webhook contract (Phase 1 bridge)

Revenue loop posting now supports a real publish bridge via:

- Setting: `REVENUE_LOOP_PUBLISHER_WEBHOOK_URL`
- Provider mode: `REVENUE_LOOP_PUBLISHER_PROVIDER` (`stub` or `buffer`)
- Optional secret header: `X-Automation-Publisher-Secret` (set `REVENUE_LOOP_PUBLISHER_WEBHOOK_SECRET`)

When set, `posting_service.post_content` sends:

- **Method:** `POST`
- **Content-Type:** `application/json`
- **Payload shape:**
  - `event` = `publish_short_form`
  - `source` = `creator_ops_revenue_loop`
  - `content_id` (string UUID)
  - `post_id` (string UUID)
  - `platform` (`instagram` or `tiktok`)
  - `caption` (string)
  - `script_text` (string, optional empty)
  - `tracking_url` (string URL)
  - `media_url` (string URL, optional)

Expected success response JSON:

- `published` (boolean; should be `true`)
- One of `video_url` / `post_url` / `permalink_url` / `url`
- Optional `external_post_id`
- Optional extra fields (ignored by caller)

Failure behavior:

- If `REVENUE_LOOP_PUBLISHING_REQUIRE_REAL=false` (default), failures fallback to simulation URL.
- If `REVENUE_LOOP_PUBLISHING_REQUIRE_REAL=true`, posting fails and Celery retries.

### Built-in local endpoint

This repo now includes a minimal endpoint that implements this contract:

- `POST /api/publisher/execute`
- File: `app/routes/publisher_bridge.py`
- Service adapters: `app/services/publisher_bridge_service.py`
  - `InstagramPublisherAdapter` (stub)
  - `TikTokPublisherAdapter` (stub)
- Behavior: validates secret header (if configured), routes by `platform` to adapter/provider mode.

### Buffer mode

Set:

- `REVENUE_LOOP_PUBLISHER_PROVIDER=buffer`
- In dashboard: **Settings → Providers → Buffer**
  - `provider.buffer.access_token` (secret)
  - `provider.buffer.instagram_profile_id` (optional)
  - `provider.buffer.tiktok_profile_id` (optional)
  - `provider.buffer.api_base_url` (optional)

In this mode, the bridge posts to Buffer API (`/updates/create.json`) and returns normalized publish output to the revenue loop.

Retry/error behavior:

- Transient errors (timeouts, 429, 5xx) return `503` so caller can retry.
- Permanent errors (bad config, invalid payload/4xx) return `400`.

Health check endpoint:

- `GET /api/publisher/health`
- Returns provider mode + configuration booleans (and requires secret header if configured).

Example local wiring:

- Docker network URL: `REVENUE_LOOP_PUBLISHER_WEBHOOK_URL=http://api:8000/api/publisher/execute`
- Host URL: `REVENUE_LOOP_PUBLISHER_WEBHOOK_URL=http://127.0.0.1:8000/api/publisher/execute`

## Definition of done (operational)

1. `GET /api/ready` returns `database` and `redis` ok.
2. Celery worker + Beat running; scheduler entries include `revenue-orchestrator-every-10m`.
3. After 10+ minutes, `audit_logs` contains `revenue_orchestrator_cycle` entries.

## Revenue disclaimer

**This software does not generate revenue by itself.** Gross revenue depends on audience, offers, compliance, and paid traffic. The loop above only **measures and records** what your stack already ingests.

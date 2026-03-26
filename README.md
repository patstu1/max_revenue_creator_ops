# Creator Ops — Max Revenue

FastAPI + Next.js + PostgreSQL + Redis + Celery. Full creator operations: trends, content, distribution, attribution, optimization, and a **revenue orchestrator** audit loop.

## Requirements

- Docker + Docker Compose (recommended)
- Python **3.12+** for backend tests (matches `backend/Dockerfile`)

## Quick start

1. **Start Docker Desktop** and wait until it’s fully running.
2. In the project folder:

```bash
make setup
```

That single command: creates `.env` if needed, merges **new keys** from `.env.example` into `.env` (without overwriting yours), fixes old `POSTGRES_PASSWORD=change_me`, generates `SECRET_KEY`, builds, starts containers, runs migrations, seeds the owner user. If your **local** Postgres volume was created with a mismatched password, the script **resets that Docker volume once** and retries (dev only).

**After `git pull`:** new environment keys are merged automatically if you run `make sync-env` once—or install the optional git hook: **`make install-hooks`** (runs `sync_env_from_example.py` after every `git pull` / merge). Migrations apply automatically whenever you start the stack (see below)—you do not need to remember `make migrate` for normal dev.

**Docker images:** `make up` and `make setup` only rebuild images when `backend/requirements.txt` or Dockerfile (or frontend `package.json` / lock) change—no manual `docker compose build` after every pull unless you change dependencies.

**Nuclear option** (delete local DB + Redis volumes, then full setup):

```bash
make setup-fresh
```

Set `CREATOR_OPS_NO_AUTO_RESET=1` before `make setup` if you want the script to **not** auto-reset the DB on password errors (you’ll fix `.env` / volumes yourself).

### Automatic migrations

Docker Compose includes a one-shot **`migrate`** service that runs `alembic upgrade head` **before** `api`, `worker`, and `scheduler` start. So `docker compose up` (and `make up`) always applies the latest schema—no separate migration step in daily workflow. Requires **Docker Compose v2** (Docker Desktop current builds).

- **Frontend:** http://localhost:3000  
- **API docs:** http://localhost:8000/docs  
- **Seed default login:** `owner@creatorops.local` / `owner1234!` (see `backend/seed.py`)

### What “fully built” means here

Docker does **not** write your product logic for you—but once `make up` is running, the **whole runtime is already there**: Postgres, Redis, API (with hot reload), Celery workers, scheduler, Next.js, and migrations on startup. That *is* the machine at work.

When you “add APIs,” you add Python routes under `backend/app/routes/`, wire them in `backend/app/routes/__init__.py`, and hit **Save**. Uvicorn reloads; the new endpoints show up at `/docs`. No extra build step for a new route in dev.

What still needs **you** (or generated code): **what** each endpoint *does*—validation, DB queries, calls to Stripe/OpenAI, business rules. Infrastructure can’t invent those. Optional: put long work in **Celery tasks** (`backend/app/tasks/`) so the API returns fast and workers process in the background; after you change task code, restart the **worker** container if jobs don’t pick up the new logic (`docker compose restart worker`).

So: the system **is** fully built as a platform. “The machine goes to work” = containers running + your handlers defining behavior. If something doesn’t start, check `docker compose ps` and `make logs-api`.

## Commands

| Command | Description |
|--------|-------------|
| `make setup` | First-time: `.env`, `SECRET_KEY`, build, up, migrate, seed |
| `make sync-env` | Append missing keys from `.env.example` → `.env` (safe after pulls) |
| `make up` | Start stack (migrations run automatically via `migrate` service) |
| `make down` | Stop stack |
| `make migrate` | `alembic upgrade head` (manual; usually unnecessary locally) |
| `make seed` | Seed roles + owner |
| `make test` | Backend pytest (starts DB/Redis/migrate as needed) |
| `make doctor` | Quick check: `alembic current` + API process (stack must be up) |
| `make install-hooks` | One-time: git `post-merge` hook runs `sync-env` after pulls |

## Security

- **Secrets:** Provider/API keys stored as `is_secret` settings are **Fernet-encrypted at rest** (`system_settings.encrypted_value`), keyed from `SECRET_KEY`. Rotate `SECRET_KEY` only with a migration plan; changing it invalidates existing ciphertext.
- **JWT:** The browser stores the access token in a cookie (read by JS for `Authorization: Bearer`). For production, prefer HTTPS, short token TTL, and tightening CORS.

## Autonomous revenue loop (Celery Beat)

Background tasks (see `app/celery_app.py` + `app/tasks/revenue_loop_tasks.py`): daily OpenAI content generation (3 items), posting + Bitly links every 2h, metrics every 4h, evaluation every 6h, ads-ready promotion every 6h. Tables: `content_items`, `performance_logs`, `decisions`.

**Required for the loop:** `OPENAI_API_KEY`, `BITLY_API_KEY` in `.env`. API: `POST /api/automation/run-cycle` (admin), `GET /api/automation/status`, `GET /api/automation/winners`.

## Revenue loop (legacy doc)

See [`docs/REVENUE_LOOP.md`](docs/REVENUE_LOOP.md).

## CI

GitHub Actions runs migrations + pytest on push/PR (`.github/workflows/ci.yml`).

## Estimated monthly revenue

**Not estimable from code.** Gross revenue depends on traffic, niche, offers, ad spend, and execution. This repository is **infrastructure**; it does not imply a minimum or maximum income.

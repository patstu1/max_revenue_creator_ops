.PHONY: setup setup-fresh up down build rebuild migrate seed logs logs-api logs-web logs-worker shell-api shell-web shell-db reset-db restart status test sync-env doctor install-hooks fresh \
	stripe-setup stripe-listen stripe-status stripe-proof stripe-test run-engine

# Full local bootstrap (Docker must be running). Fixes .env, migrates, seeds; auto-resets DB volume on password mismatch.
setup:
	bash scripts/setup.sh

# Same as setup but always wipes local Postgres/Redis Docker volumes first.
setup-fresh:
	docker compose down -v
	$(MAKE) setup

# Starts stack; rebuilds backend/web images only when requirements or package files changed.
up:
	bash scripts/ensure_backend_build.sh
	bash scripts/ensure_web_build.sh
	docker compose up -d

install-hooks:
	bash scripts/install-git-hooks.sh

down:
	docker compose down

build:
	docker compose build

rebuild:
	docker compose build --no-cache

migrate:
	docker compose exec api alembic upgrade head

seed:
	docker compose exec api python seed.py

logs:
	docker compose logs -f

logs-api:
	docker compose logs -f api

logs-web:
	docker compose logs -f web

logs-worker:
	docker compose logs -f worker

shell-api:
	docker compose exec api bash

shell-web:
	docker compose exec web sh

shell-db:
	docker compose exec postgres psql -U creator_ops -d creator_ops

reset-db:
	docker compose exec api alembic downgrade base
	docker compose exec api alembic upgrade head
	docker compose exec api python seed.py

restart:
	docker compose restart

status:
	docker compose ps

# Backend tests (starts postgres/redis/migrate so integration tests work).
test:
	bash scripts/ensure_backend_build.sh
	docker compose run --rm api pytest /app/tests -v

# Add any new keys from .env.example into .env (does not overwrite).
sync-env:
	python3 scripts/sync_env_from_example.py

# Quick health: DB reachable + migrations at head (after stack is up).
doctor:
	docker compose exec -T api alembic current
	docker compose exec -T api python -c "print('api ok')"

fresh: down
	bash scripts/ensure_backend_build.sh
	bash scripts/ensure_web_build.sh
	docker compose up -d
	sleep 8
	docker compose exec api python seed.py

# --- Stripe local dev (verified revenue loop) ---
# Default: Docker stripe-listener (STRIPE_SECRET_KEY in .env). Host Stripe CLI optional.
stripe-setup:
	bash scripts/stripe_local_setup.sh

stripe-listen:
	@echo "Docker Stripe forwarder (uses STRIPE_SECRET_KEY from .env). Logs: docker compose --profile stripe logs -f stripe-listener"
	docker compose --profile stripe up stripe-listener

stripe-status:
	@curl -sS http://127.0.0.1:8000/api/automation/debug/stripe-status | python3 -m json.tool

stripe-proof:
	bash scripts/stripe_proof_orchestrator.sh

stripe-test: stripe-proof

# Execution layer: 5 posts + tracking URLs + Stripe checkout URLs (requires stack + optional STRIPE_SECRET_KEY).
run-engine:
	docker compose exec -T api python scripts/run_engine.py

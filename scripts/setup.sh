#!/usr/bin/env bash
# Local bootstrap: Docker check, .env fix, SECRET_KEY, build, up, migrate, seed.
# If Postgres password doesn’t match an old volume, resets that volume once (local dev only).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> Creator Ops — setup"

if ! docker info >/dev/null 2>&1; then
  echo ""
  echo "ERROR: Docker isn’t running. Open Docker Desktop and wait until it’s fully started, then run:"
  echo "  make setup"
  echo ""
  exit 1
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "    Created .env from .env.example"
fi

python3 scripts/sync_env_from_example.py || true

python3 <<'PY'
import pathlib
import re
import secrets

p = pathlib.Path(".env")
text = p.read_text()
changed = False

# Old copies used change_me — breaks if Postgres was ever created with compose defaults
if re.search(r"^POSTGRES_PASSWORD=change_me\s*$", text, re.MULTILINE):
    text = re.sub(
        r"^POSTGRES_PASSWORD=change_me\s*$",
        "POSTGRES_PASSWORD=creator_ops_secret",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    changed = True
    print("    Fixed POSTGRES_PASSWORD (change_me → creator_ops_secret)")

if re.search(r"^SECRET_KEY=change-me-to-a-random-secret-key\s*$", text, re.MULTILINE):
    text = re.sub(
        r"^SECRET_KEY=change-me-to-a-random-secret-key\s*$",
        "SECRET_KEY=" + secrets.token_hex(32),
        text,
        count=1,
        flags=re.MULTILINE,
    )
    changed = True
    print("    Generated SECRET_KEY in .env")

if changed:
    p.write_text(text)
else:
    print("    .env already configured (skipped template fixes)")
PY

echo "==> Building (only if deps/Dockerfiles changed) and starting Docker stack..."
bash scripts/ensure_backend_build.sh
bash scripts/ensure_web_build.sh
docker compose up -d

wait_for_postgres() {
  for _ in $(seq 1 90); do
    if docker compose exec -T postgres pg_isready -U creator_ops -d creator_ops >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  echo "ERROR: Postgres did not become ready in time."
  exit 1
}

wait_for_postgres
sleep 5

for _ in $(seq 1 60); do
  if docker compose exec -T api python -c "print(1)" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

echo "==> Database: migrate + seed"

run_migrate() {
  docker compose exec -T api alembic upgrade head 2>&1
}

run_seed() {
  docker compose exec -T api python seed.py 2>&1
}

set +e
mout=$(run_migrate)
mcode=$?
set -e

if [[ $mcode -ne 0 ]]; then
  if echo "$mout" | grep -qiE 'password authentication failed|InvalidPasswordError'; then
    if [[ "${CREATOR_OPS_NO_AUTO_RESET:-}" == "1" ]]; then
      echo "$mout"
      echo ""
      echo "ERROR: Password mismatch. Run manually: docker compose down -v && make setup"
      exit 1
    fi
    echo ""
    echo "==> Local Postgres volume doesn’t match this .env — resetting Docker volume once (dev only)..."
    docker compose down -v
    docker compose up -d --build
    wait_for_postgres
    sleep 8
    docker compose exec -T api alembic upgrade head
    docker compose exec -T api python seed.py
  else
    echo "$mout"
    exit 1
  fi
else
  set +e
  sout=$(run_seed)
  scode=$?
  set -e
  if [[ $scode -ne 0 ]]; then
    echo "$sout"
    exit 1
  fi
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Ready."
echo "  App:   http://localhost:3000"
echo "  API:   http://localhost:8000/docs"
echo "  Login: owner@creatorops.local  /  owner1234!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "Tip: next time you only need:  make up"
echo "     To wipe local DB and re-run this:  make setup-fresh"
echo ""

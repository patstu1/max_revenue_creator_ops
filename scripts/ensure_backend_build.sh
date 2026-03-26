#!/usr/bin/env bash
# Rebuild api/worker/scheduler/migrate images when requirements.txt or Dockerfile change (or first run).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
STAMP="$ROOT/backend/.requirements-build.stamp"
FILES=(
  "$ROOT/backend/requirements.txt"
  "$ROOT/backend/Dockerfile"
)

_hash() {
  if command -v shasum >/dev/null 2>&1; then
    cat "${FILES[@]}" | shasum -a 256 | awk '{print $1}'
  elif command -v sha256sum >/dev/null 2>&1; then
    cat "${FILES[@]}" | sha256sum | awk '{print $1}'
  else
    echo ""
  fi
}

CURRENT="$(_hash)"
if [[ -z "$CURRENT" ]]; then
  echo "WARN: install shasum (macOS) or sha256sum (Linux) for smart rebuilds; building backend anyway..."
  docker compose build api worker scheduler migrate
  exit 0
fi

if [[ -f "$STAMP" ]] && [[ "$(cat "$STAMP")" == "$CURRENT" ]]; then
  echo "Backend Docker images: skip build (requirements.txt + Dockerfile unchanged)."
  exit 0
fi

echo "Backend Docker images: building (requirements or Dockerfile changed, or first run)..."
docker compose build api worker scheduler migrate
echo "$CURRENT" > "$STAMP"

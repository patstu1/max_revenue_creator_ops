#!/usr/bin/env bash
# Rebuild web image when frontend package files or Dockerfile change (or first run).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
STAMP="$ROOT/frontend/.npm-build.stamp"
FILES=(
  "$ROOT/frontend/package.json"
  "$ROOT/frontend/package-lock.json"
  "$ROOT/frontend/Dockerfile"
)

_hash() {
  if command -v shasum >/dev/null 2>&1; then
    cat "${FILES[@]}" 2>/dev/null | shasum -a 256 | awk '{print $1}'
  elif command -v sha256sum >/dev/null 2>&1; then
    cat "${FILES[@]}" 2>/dev/null | sha256sum | awk '{print $1}'
  else
    echo ""
  fi
}

for f in "${FILES[@]}"; do
  if [[ ! -f "$f" ]]; then
    echo "WARN: missing $f — building web image anyway..."
    docker compose build web
    exit 0
  fi
done

CURRENT="$(_hash)"
if [[ -z "$CURRENT" ]]; then
  docker compose build web
  exit 0
fi

if [[ -f "$STAMP" ]] && [[ "$(cat "$STAMP")" == "$CURRENT" ]]; then
  echo "Web Docker image: skip build (package.json / lock / Dockerfile unchanged)."
  exit 0
fi

echo "Web Docker image: building (npm deps or Dockerfile changed, or first run)..."
docker compose build web
echo "$CURRENT" > "$STAMP"

#!/usr/bin/env bash
# Optional: after git pull/merge, sync .env from .env.example (new keys only).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOOK_DIR="$(cd "$ROOT" && git rev-parse --git-dir 2>/dev/null)/hooks" || {
  echo "ERROR: not a git repository"
  exit 1
}
mkdir -p "$HOOK_DIR"
HOOK="$HOOK_DIR/post-merge"
cat > "$HOOK" << 'EOS'
#!/bin/sh
# Installed by scripts/install-git-hooks.sh
ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT" || exit 0
if command -v python3 >/dev/null 2>&1; then
  python3 scripts/sync_env_from_example.py 2>/dev/null || true
fi
echo "[post-merge] If requirements or package.json changed, run: make up"
EOS
chmod +x "$HOOK"
echo "Installed $HOOK (runs sync_env_from_example.py after git pull/merge)."
echo "Optional: chmod -x $HOOK to disable."

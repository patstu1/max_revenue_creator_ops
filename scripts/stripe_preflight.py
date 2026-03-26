#!/usr/bin/env python3
"""
Fail-fast checks before Stripe local proof (repo-root .env + live API).
Does not print secret values; may print key length for diagnostics.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Stripe CLI rejects keys shorter than 12 chars; real sk_/rk_ keys are much longer.
MIN_STRIPE_SECRET_LEN = 50


def parse_dotenv(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k = k.strip()
        v = v.strip().strip("'").strip('"')
        if k and k not in out:
            out[k] = v
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Stripe local proof preflight")
    ap.add_argument(
        "--require-api-webhook-secret",
        action="store_true",
        help="Fail if GET stripe-status reports stripe_webhook_secret_loaded=false",
    )
    args = ap.parse_args()

    os.chdir(ROOT)
    env_path = ROOT / ".env"
    if not env_path.exists():
        print("✗ No .env at repo root — run make setup or cp .env.example .env", file=sys.stderr)
        return 1

    env = parse_dotenv(env_path)
    sk = (env.get("STRIPE_SECRET_KEY") or "").strip()
    wh = (env.get("STRIPE_WEBHOOK_SECRET") or "").strip()

    errs: list[str] = []

    if not sk:
        errs.append("STRIPE_SECRET_KEY missing or empty in .env")
    else:
        ok_prefix = bool(re.match(r"^(sk|rk)_(test|live)_", sk))
        if not ok_prefix:
            errs.append(
                "STRIPE_SECRET_KEY must start with sk_test_, sk_live_, rk_test_, or rk_live_ "
                "(not a publishable pk_ key or whsec_ webhook secret)"
            )
        if "..." in sk:
            errs.append(
                "STRIPE_SECRET_KEY contains '...' — replace with the full key from Stripe Dashboard"
            )
        if len(sk) < MIN_STRIPE_SECRET_LEN:
            errs.append(
                f"STRIPE_SECRET_KEY is only {len(sk)} chars (need >= {MIN_STRIPE_SECRET_LEN}); "
                "listener will fail with 'API key provided is too short'"
            )

    base = (env.get("PUBLIC_API_BASE_URL") or "http://127.0.0.1:8000").rstrip("/")

    try:
        urllib.request.urlopen(base + "/health", timeout=5)
    except OSError as e:
        errs.append(f"API not reachable at {base}/health ({e!s}) — run make up")

    status_dev: bool | None = None
    status_sk: bool | None = None
    status_wh: bool | None = None
    try:
        req = urllib.request.urlopen(base + "/api/automation/debug/stripe-status", timeout=5)
        body = json.loads(req.read().decode())
        status_dev = bool(body.get("automation_dev_routes_enabled"))
        status_sk = bool(body.get("stripe_secret_loaded"))
        status_wh = bool(body.get("stripe_webhook_secret_loaded"))
        if not status_sk and sk and len(sk) >= MIN_STRIPE_SECRET_LEN:
            errs.append(
                "API reports stripe_secret_loaded=false but .env looks long enough — "
                "restart api after editing .env (docker compose restart api)"
            )
        if not status_dev:
            errs.append("API reports automation_dev_routes_enabled=false — fix .env and restart api")
        if args.require_api_webhook_secret and not status_wh:
            errs.append(
                "API reports stripe_webhook_secret_loaded=false — "
                "orchestrator should sync STRIPE_WEBHOOK_SECRET and restart api"
            )
    except OSError as e:
        errs.append(f"Could not GET {base}/api/automation/debug/stripe-status ({e!s})")

    if errs:
        print("✗ Stripe preflight failed:", file=sys.stderr)
        for e in errs:
            print(f"  • {e}", file=sys.stderr)
        print("", file=sys.stderr)
        print("Listener auth: docker-compose sets stripe-listener env STRIPE_API_KEY from host", file=sys.stderr)
        print("  STRIPE_SECRET_KEY (Compose substitutes ${STRIPE_SECRET_KEY} when the container is created).", file=sys.stderr)
        print(f"  .env STRIPE_SECRET_KEY length (chars, not value): {len(sk)}", file=sys.stderr)
        return 1

    print("✓ Stripe preflight OK")
    print(f"  STRIPE_SECRET_KEY length (chars): {len(sk)}")
    print(f"  STRIPE_WEBHOOK_SECRET in .env: {bool(wh)}")
    print(f"  API stripe_webhook_secret_loaded: {status_wh}")
    print(f"  API: {base}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

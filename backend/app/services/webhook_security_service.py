from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import urlencode


def canonical_query_string(items: list[tuple[str, str]]) -> str:
    ordered = sorted((str(k), str(v)) for k, v in items)
    return urlencode(ordered, doseq=True)


def canonical_body_for_signing(raw_body: bytes) -> str:
    payload = (raw_body or b"").decode("utf-8", errors="ignore")
    stripped = payload.strip()
    if not stripped:
        return ""
    try:
        obj = json.loads(stripped)
        return json.dumps(obj, separators=(",", ":"), sort_keys=True, ensure_ascii=True)
    except Exception:
        return stripped


def payload_hash(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_expected_signature(secret: str, timestamp: str, payload: str) -> str:
    msg = f"{timestamp}.{payload}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_hmac_signature(
    *,
    secret: str,
    timestamp: str | None,
    signature: str | None,
    payload: str,
    tolerance_seconds: int = 300,
    now_epoch_seconds: int | None = None,
) -> tuple[bool, str]:
    if not secret:
        return False, "missing_secret"
    if not timestamp:
        return False, "missing_timestamp"
    if not signature:
        return False, "missing_signature"
    try:
        ts = int(timestamp)
    except Exception:
        return False, "invalid_timestamp"
    now = int(now_epoch_seconds if now_epoch_seconds is not None else time.time())
    if abs(now - ts) > int(tolerance_seconds):
        return False, "timestamp_out_of_tolerance"
    expected = build_expected_signature(secret, timestamp, payload)
    ok = hmac.compare_digest(expected, signature.strip().lower())
    if not ok:
        return False, "invalid_signature"
    return True, "ok"


def build_event_idempotency_key(
    *,
    source_system: str,
    event_id: str | None,
    payload: str,
) -> str:
    if event_id and event_id.strip():
        return f"{source_system}:{event_id.strip()}"
    return f"{source_system}:hash:{payload_hash(payload)}"

"""Web Push delivery using VAPID (pywebpush)."""

from __future__ import annotations

import json
from typing import Any

import structlog

from app.config import settings

logger = structlog.get_logger()


def _subscription_info(endpoint: str, p256dh: str, auth: str) -> dict[str, str]:
    return {"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}}


def send_web_push(
    *,
    endpoint: str,
    p256dh: str,
    auth: str,
    title: str,
    body: str,
    icon_url: str | None = None,
    action_url: str | None = None,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not settings.VAPID_PRIVATE_KEY or not settings.VAPID_PUBLIC_KEY:
        logger.warning("webpush_missing_vapid")
        return {"ok": False, "skipped": True, "reason": "vapid_not_configured"}

    try:
        from pywebpush import WebPushException, webpush
    except ImportError:
        logger.error("pywebpush_not_installed")
        return {"ok": False, "error": "pywebpush_not_installed"}

    payload = {
        "title": title,
        "body": body,
        "icon": icon_url,
        "data": {**(data or {}), "url": action_url} if action_url else (data or {}),
    }
    sub = _subscription_info(endpoint, p256dh, auth)
    vapid_claims = {"sub": settings.VAPID_SUBJECT}

    try:
        webpush(
            subscription_info=sub,
            data=json.dumps(payload),
            vapid_private_key=settings.VAPID_PRIVATE_KEY,
            vapid_claims=vapid_claims,
        )
        return {"ok": True}
    except WebPushException as e:
        logger.warning("webpush_failed", error=str(e))
        return {"ok": False, "error": str(e)}

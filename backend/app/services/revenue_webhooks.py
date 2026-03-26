"""Fire-and-forget JSON webhooks for ads handoff and owned-channel automation hooks."""

from __future__ import annotations

import structlog

from app.config import settings

logger = structlog.get_logger()


def post_json(url: str, payload: dict, *, timeout_sec: float = 4.0) -> bool:
    u = (url or "").strip()
    if not u:
        return False
    try:
        import httpx

        r = httpx.post(u, json=payload, timeout=timeout_sec)
        r.raise_for_status()
        return True
    except Exception as exc:
        logger.warning("revenue_webhook_post_failed", url=u[:120], error=str(exc))
        return False


def emit_ads_ready_batch(items: list[dict]) -> bool:
    url = (settings.REVENUE_LOOP_ADS_READY_WEBHOOK_URL or "").strip()
    if not url or not items:
        return False
    return post_json(
        url,
        {
            "event": "revenue_loop_ads_ready",
            "source": "creator_ops",
            "items": items,
        },
    )


def emit_owned_channel_signal(event: str, payload: dict) -> bool:
    url = (settings.REVENUE_LOOP_OWNED_CHANNEL_WEBHOOK_URL or "").strip()
    if not url or not settings.REVENUE_LOOP_OWNED_CHANNEL_WEBHOOK_ENABLED:
        return False
    body = {"event": event, "source": "creator_ops", **payload}
    return post_json(url, body)

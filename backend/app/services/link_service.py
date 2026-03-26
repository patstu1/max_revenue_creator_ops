"""Bitly short links for tracked URLs."""

from __future__ import annotations

import httpx
import structlog

from app.config import settings

logger = structlog.get_logger()


def _require_bitly() -> str:
    token = (settings.BITLY_API_KEY or "").strip()
    if not token:
        raise RuntimeError(
            "BITLY_API_KEY is not set. Add it to .env to create tracked short links."
        )
    return token


def create_bitly_link(long_url: str) -> str:
    """
    Create a bit.ly (or configured domain) short link via Bitly API v4.
    """
    token = _require_bitly()
    base = settings.BITLY_API_URL.rstrip("/")
    url = f"{base}/bitlinks"
    body = {"long_url": long_url}
    with httpx.Client(timeout=30.0) as client:
        r = client.post(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        r.raise_for_status()
        data = r.json()
    short = data.get("link") or data.get("id")
    if not short:
        raise RuntimeError(f"Bitly response missing link: {data}")
    if not short.startswith("http"):
        short = f"https://{short}"
    logger.info("revenue_loop_bitly_created", long_url=long_url[:200], short=short)
    return short

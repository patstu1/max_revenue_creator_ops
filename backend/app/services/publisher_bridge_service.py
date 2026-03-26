"""Provider adapter interface for revenue-loop publisher bridge."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone

import httpx
import structlog
from pydantic import BaseModel, Field

from app.config import settings
from app.services.provider_registry import get_provider_config

logger = structlog.get_logger()


class TransientPublishError(RuntimeError):
    """Retryable publisher failure (timeouts/5xx/rate limits)."""


class PermanentPublishError(RuntimeError):
    """Non-retryable publisher failure (bad config/invalid payload)."""


class PublishRequest(BaseModel):
    event: str = Field(..., max_length=100)
    source: str | None = Field(None, max_length=100)
    content_id: str = Field(..., min_length=8, max_length=100)
    post_id: str = Field(..., min_length=8, max_length=100)
    platform: str = Field(..., min_length=2, max_length=32)
    caption: str = Field("", max_length=16000)
    script_text: str = Field("", max_length=64000)
    tracking_url: str = Field(..., min_length=8, max_length=3000)
    media_url: str | None = Field(None, max_length=3000)
    force_fail: bool = False


class PublishResult(BaseModel):
    published: bool
    external_post_id: str
    permalink_url: str
    video_url: str
    publisher: str
    published_at: str


class PublisherAdapter(ABC):
    platform: str = ""

    @abstractmethod
    def publish(self, req: PublishRequest) -> PublishResult:
        ...


class InstagramPublisherAdapter(PublisherAdapter):
    platform = "instagram"

    def publish(self, req: PublishRequest) -> PublishResult:
        # Stub implementation for Phase 1: deterministic success payload.
        now = datetime.now(timezone.utc).isoformat()
        ext = f"ig-sim-{req.post_id}"
        return PublishResult(
            published=True,
            external_post_id=ext,
            permalink_url=req.tracking_url,
            video_url=req.tracking_url,
            publisher="instagram_stub_adapter",
            published_at=now,
        )


class TikTokPublisherAdapter(PublisherAdapter):
    platform = "tiktok"

    def publish(self, req: PublishRequest) -> PublishResult:
        # Stub implementation for Phase 1: deterministic success payload.
        now = datetime.now(timezone.utc).isoformat()
        ext = f"tt-sim-{req.post_id}"
        return PublishResult(
            published=True,
            external_post_id=ext,
            permalink_url=req.tracking_url,
            video_url=req.tracking_url,
            publisher="tiktok_stub_adapter",
            published_at=now,
        )


ADAPTERS: dict[str, PublisherAdapter] = {
    "instagram": InstagramPublisherAdapter(),
    "tiktok": TikTokPublisherAdapter(),
}


def _buffer_profile_id_for_platform(platform: str, *, cfg: dict) -> str:
    if platform == "instagram":
        return (cfg.get("instagram_profile_id") or "").strip()
    if platform == "tiktok":
        return (cfg.get("tiktok_profile_id") or "").strip()
    return ""


async def _buffer_publish(session, req: PublishRequest) -> PublishResult:
    # Prefer dashboard provider config; fall back to env to avoid breaking existing setups.
    cfg = await get_provider_config(session, "buffer")
    token = (cfg.get("access_token") or settings.BUFFER_ACCESS_TOKEN or "").strip()
    if not token:
        raise PermanentPublishError("BUFFER_ACCESS_TOKEN is not configured")
    profile_id = _buffer_profile_id_for_platform((req.platform or "").strip().lower(), cfg=cfg) or (
        (settings.BUFFER_INSTAGRAM_PROFILE_ID or "").strip()
        if (req.platform or "").strip().lower() == "instagram"
        else (settings.BUFFER_TIKTOK_PROFILE_ID or "").strip()
    )
    if not profile_id:
        raise PermanentPublishError(f"Buffer profile id missing for platform '{req.platform}'")

    text = (req.caption or "").strip()
    if req.tracking_url:
        text = f"{text}\n\n{req.tracking_url}" if text else req.tracking_url

    api_base = (cfg.get("api_base_url") or settings.BUFFER_API_BASE_URL or "https://api.bufferapp.com/1").rstrip("/")
    endpoint = f"{api_base}/updates/create.json"
    payload = {
        "access_token": token,
        "profile_ids[]": [profile_id],
        "text": text[:5000],
        "shorten": False,
        "now": True,
    }
    if req.media_url:
        payload["media[photo]"] = req.media_url
    with httpx.Client(timeout=30.0) as client:
        try:
            resp = client.post(endpoint, data=payload)
        except httpx.TimeoutException as exc:
            raise TransientPublishError("Buffer publish timed out") from exc
        except httpx.HTTPError as exc:
            raise TransientPublishError(f"Buffer network error: {exc}") from exc

        if resp.status_code >= 500 or resp.status_code == 429:
            raise TransientPublishError(f"Buffer transient HTTP error: {resp.status_code}")
        if resp.status_code >= 400:
            detail = (resp.text or "")[:500]
            raise PermanentPublishError(f"Buffer rejected request ({resp.status_code}): {detail}")
        data = resp.json() if (resp.text or "").strip() else {}

    if not isinstance(data, dict):
        raise TransientPublishError("Buffer response was not JSON object")
    if data.get("success") is False:
        raise PermanentPublishError(f"Buffer returned success=false: {(str(data)[:500])}")

    update = data.get("updates", [{}])[0] if isinstance(data, dict) else {}
    external_id = str(update.get("id") or data.get("id") or f"buffer-{req.post_id}")
    if not external_id:
        raise TransientPublishError("Buffer response missing update id")
    return PublishResult(
        published=True,
        external_post_id=external_id,
        permalink_url=req.tracking_url,
        video_url=req.tracking_url,
        publisher="buffer",
        published_at=datetime.now(timezone.utc).isoformat(),
    )


def execute_publish_request(req: PublishRequest) -> PublishResult:
    platform = (req.platform or "").strip().lower()
    if platform not in ADAPTERS:
        raise ValueError(f"Unsupported platform '{platform}'")
    if req.force_fail:
        raise TransientPublishError("Forced failure")
    provider = (settings.REVENUE_LOOP_PUBLISHER_PROVIDER or "stub").strip().lower()
    if settings.is_production and provider != "buffer":
        raise PermanentPublishError("Production publisher provider must be 'buffer'")
    if provider == "buffer":
        raise RuntimeError("buffer provider requires async execute path")
    else:
        adapter = ADAPTERS[platform]
        out = adapter.publish(req)
    logger.info(
        "publisher_adapter_executed",
        platform=platform,
        content_id=req.content_id,
        post_id=req.post_id,
        adapter=out.publisher,
        provider=provider,
    )
    return out


async def execute_publish_request_async(session, req: PublishRequest) -> PublishResult:
    platform = (req.platform or "").strip().lower()
    if platform not in ADAPTERS:
        raise ValueError(f"Unsupported platform '{platform}'")
    if req.force_fail:
        raise TransientPublishError("Forced failure")
    provider = (settings.REVENUE_LOOP_PUBLISHER_PROVIDER or "stub").strip().lower()
    if settings.is_production and provider != "buffer":
        raise PermanentPublishError("Production publisher provider must be 'buffer'")
    if settings.REVENUE_LOOP_PUBLISHING_REQUIRE_REAL and provider != "buffer":
        raise PermanentPublishError(
            "Real publishing is required; set REVENUE_LOOP_PUBLISHER_PROVIDER=buffer"
        )
    if provider == "buffer":
        out = await _buffer_publish(session, req)
    else:
        out = ADAPTERS[platform].publish(req)
    logger.info(
        "publisher_adapter_executed",
        platform=platform,
        content_id=req.content_id,
        post_id=req.post_id,
        adapter=out.publisher,
        provider=provider,
    )
    return out


def publisher_health_snapshot() -> dict:
    provider = (settings.REVENUE_LOOP_PUBLISHER_PROVIDER or "stub").strip().lower()
    require_real = bool(settings.REVENUE_LOOP_PUBLISHING_REQUIRE_REAL)
    webhook_configured = bool((settings.REVENUE_LOOP_PUBLISHER_WEBHOOK_URL or "").strip())
    if provider != "buffer":
        ok = not require_real
        issues = []
        if require_real:
            issues.append("real_mode_requires_buffer_provider")
        if not webhook_configured:
            issues.append("publisher_webhook_missing")
        return {
            "ok": ok,
            "provider": provider,
            "details": {
                "mode": "stub",
                "real_publishing_required": require_real,
                "publisher_webhook_configured": webhook_configured,
                "issues": issues,
            },
        }
    token = (settings.BUFFER_ACCESS_TOKEN or "").strip()
    ig = (settings.BUFFER_INSTAGRAM_PROFILE_ID or "").strip()
    tt = (settings.BUFFER_TIKTOK_PROFILE_ID or "").strip()
    ok = bool(token and (ig or tt))
    if require_real and not webhook_configured:
        ok = False
    return {
        "ok": ok,
        "provider": "buffer",
        "details": {
            "buffer_api_base_url": (settings.BUFFER_API_BASE_URL or "").rstrip("/"),
            "buffer_access_token_loaded": bool(token),
            "instagram_profile_loaded": bool(ig),
            "tiktok_profile_loaded": bool(tt),
            "real_publishing_required": require_real,
            "publisher_webhook_configured": webhook_configured,
        },
    }


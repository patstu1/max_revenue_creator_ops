"""Publish platform content and attach Bitly-tracked links."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import httpx
import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.metrics_business import PUBLISH_LIFECYCLE_EVENTS
from app.models.revenue_loop import ContentItem, RLContentPost
from app.services import link_service, revenue_loop_attribution_service, seasoning_scale_service

logger = structlog.get_logger()


def _fallback_video_url(item: ContentItem) -> str:
    return f"https://cdn.creator-ops.local/sim/{item.platform}/{item.id}.mp4"


def _tracked_link(long_url: str) -> str:
    try:
        return link_service.create_bitly_link(long_url)
    except Exception as exc:
        # Keep autopilot moving even if Bitly is down/misconfigured.
        logger.warning("revenue_loop_bitly_fallback_to_long_url", error=str(exc))
        return long_url


def _real_publisher_enabled() -> bool:
    return bool((settings.REVENUE_LOOP_PUBLISHER_WEBHOOK_URL or "").strip())


def _simulation_allowed() -> bool:
    return bool(settings.ALLOW_SIMULATION_PUBLISH) and not settings.is_production


def _publish_via_webhook(item: ContentItem, *, post_id: uuid.UUID, tracking_url: str) -> dict:
    url = (settings.REVENUE_LOOP_PUBLISHER_WEBHOOK_URL or "").strip()
    if not url:
        raise RuntimeError("publisher webhook not configured")
    payload = {
        "event": "publish_short_form",
        "source": "creator_ops_revenue_loop",
        "content_id": str(item.id),
        "post_id": str(post_id),
        "platform": item.platform,
        "caption": item.caption or "",
        "script_text": item.script_text or "",
        "tracking_url": tracking_url,
        "media_url": item.video_url,
    }
    headers = {"Content-Type": "application/json"}
    secret = (settings.REVENUE_LOOP_PUBLISHER_WEBHOOK_SECRET or "").strip()
    if secret:
        headers["X-Automation-Publisher-Secret"] = secret
    with httpx.Client(timeout=max(1.0, float(settings.REVENUE_LOOP_PUBLISHING_TIMEOUT_SEC))) as client:
        resp = client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json() if (resp.text or "").strip() else {}
    if isinstance(data, dict) and data.get("published") is False:
        raise RuntimeError("publisher rejected payload")
    return data if isinstance(data, dict) else {}


def post_content(session: Session, item: ContentItem) -> ContentItem:
    """
    Publish draft content via configured publisher bridge.
    Simulation is allowed only in non-production environments.
    """
    if item.status != "draft":
        return item

    post = RLContentPost(id=uuid.uuid4(), content_id=item.id)
    session.add(post)
    session.flush()
    item.content_post_id = post.id

    base = settings.PUBLIC_API_BASE_URL.rstrip("/")
    long_url = f"{base}/api/automation/track/redirect/{item.id}/{post.id}"
    item.bitly_link = _tracked_link(long_url)

    published_via = "simulated"
    meta = dict(item.machine_meta or {})
    if settings.is_production and not _real_publisher_enabled():
        raise RuntimeError("Production publish requires REVENUE_LOOP_PUBLISHER_WEBHOOK_URL")

    if _real_publisher_enabled():
        try:
            out = _publish_via_webhook(item, post_id=post.id, tracking_url=item.bitly_link or long_url)
            ext_url = (
                out.get("video_url")
                or out.get("post_url")
                or out.get("permalink_url")
                or out.get("url")
            )
            ext_post_id = out.get("external_post_id")
            if ext_url:
                item.video_url = str(ext_url)[:2000]
            else:
                item.video_url = _fallback_video_url(item)
            if ext_post_id:
                meta["external_post_id"] = str(ext_post_id)
            meta["publisher_mode"] = "webhook"
            meta["publish_state"] = "publish_pending"
            meta["publish_attempted_at"] = datetime.now(timezone.utc).isoformat()
            meta["publisher_response"] = {
                "published": bool(out.get("published", True)),
                "has_external_url": bool(ext_url),
            }
            published_via = "webhook"
            item.status = "publish_pending"
            PUBLISH_LIFECYCLE_EVENTS.labels(state="publish_pending", source="publisher_webhook").inc()
        except Exception as exc:
            logger.warning(
                "revenue_loop_real_publish_failed",
                content_id=str(item.id),
                post_id=str(post.id),
                error=str(exc),
            )
            if settings.REVENUE_LOOP_PUBLISHING_REQUIRE_REAL:
                raise
            if not _simulation_allowed():
                raise RuntimeError(
                    "Simulation fallback blocked in this environment. "
                    "Set ALLOW_SIMULATION_PUBLISH=true in non-production only."
                ) from exc
            item.video_url = _fallback_video_url(item)
            meta["publisher_mode"] = "fallback_simulation"
            meta["publish_state"] = "confirmed_via_fallback_simulation"
            meta["publisher_error"] = str(exc)[:300]
            item.status = "posted"
            PUBLISH_LIFECYCLE_EVENTS.labels(state="confirmed", source="fallback_simulation").inc()
    else:
        if settings.REVENUE_LOOP_PUBLISHING_REQUIRE_REAL:
            raise RuntimeError(
                "REVENUE_LOOP_PUBLISHING_REQUIRE_REAL=true but publisher webhook is not configured"
            )
        if not _simulation_allowed():
            raise RuntimeError(
                "Simulation publish blocked. Configure publisher webhook or run in non-production "
                "with ALLOW_SIMULATION_PUBLISH=true."
            )
        item.video_url = _fallback_video_url(item)
        meta["publisher_mode"] = "simulation"
        meta["publish_state"] = "confirmed_via_simulation"
        item.status = "posted"
        PUBLISH_LIFECYCLE_EVENTS.labels(state="confirmed", source="simulation").inc()

    item.machine_meta = meta
    if item.status not in {"posted", "publish_pending"}:
        item.status = "posted"
    session.flush()

    revenue_loop_attribution_service.record_posting_cost_if_absent(session, item.id, post.id)

    logger.info(
        "revenue_loop_content_posted",
        content_id=str(item.id),
        post_id=str(post.id),
        platform=item.platform,
        bitly=item.bitly_link,
        video_url=item.video_url,
        published_via=published_via,
    )
    return item


def apply_publish_callback(
    session: Session,
    *,
    post_id: uuid.UUID,
    state: str,
    external_post_id: str | None = None,
    permalink_url: str | None = None,
    video_url: str | None = None,
    error: str | None = None,
) -> ContentItem:
    post = session.get(RLContentPost, post_id)
    if post is None:
        raise ValueError("post not found")
    item = session.get(ContentItem, post.content_id)
    if item is None:
        raise ValueError("content not found")

    normalized = (state or "").strip().lower()
    if normalized not in {"confirmed", "failed"}:
        raise ValueError("invalid publish callback state")

    meta = dict(item.machine_meta or {})
    meta["publish_callback_state"] = normalized
    meta["publish_callback_at"] = datetime.now(timezone.utc).isoformat()
    if external_post_id:
        meta["external_post_id"] = str(external_post_id)[:255]
    if permalink_url:
        meta["external_permalink_url"] = str(permalink_url)[:2000]
    if error:
        meta["publish_error"] = str(error)[:500]

    if normalized == "confirmed":
        item.status = "posted"
        meta["publish_state"] = "confirmed"
        if video_url:
            item.video_url = str(video_url)[:2000]
        PUBLISH_LIFECYCLE_EVENTS.labels(state="confirmed", source="publisher_callback").inc()
    else:
        item.status = "publish_failed"
        meta["publish_state"] = "failed"
        PUBLISH_LIFECYCLE_EVENTS.labels(state="failed", source="publisher_callback").inc()

    item.machine_meta = meta
    session.flush()
    logger.info(
        "revenue_loop_publish_callback_applied",
        content_id=str(item.id),
        post_id=str(post_id),
        state=normalized,
    )
    return item


def fetch_next_drafts(session: Session, limit: int = 10) -> list[ContentItem]:
    return seasoning_scale_service.select_drafts_to_post(session, limit=limit)


def fetch_publish_retry_candidates(session: Session, limit: int = 10) -> list[ContentItem]:
    """
    Re-queue failed publish attempts back to draft up to max attempts.
    This keeps revenue throughput moving after transient publisher failures.
    """
    if not settings.REVENUE_LOOP_PUBLISH_RETRY_ENABLED:
        return []
    max_attempts = max(1, int(settings.REVENUE_LOOP_PUBLISH_RETRY_MAX_ATTEMPTS))
    rows = (
        session.execute(
            select(ContentItem)
            .where(ContentItem.status == "publish_failed")
            .order_by(ContentItem.updated_at.asc())
            .limit(max(1, int(limit)))
        )
        .scalars()
        .all()
    )
    out: list[ContentItem] = []
    for item in rows:
        meta = dict(item.machine_meta or {})
        retry_count = int(meta.get("publish_retry_count", 0))
        if retry_count >= max_attempts:
            continue
        meta["publish_retry_count"] = retry_count + 1
        meta["publish_retry_last_at"] = datetime.now(timezone.utc).isoformat()
        item.machine_meta = meta
        item.status = "draft"
        out.append(item)
    session.flush()
    return out

"""Publisher bridge endpoint for revenue-loop real publish handoff."""

from __future__ import annotations

import uuid

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import SyncSessionLocal
from app.deps import get_db
from app.models.canonical_attribution import ExternalEventReceipt
from app.metrics_business import WEBHOOK_SECURITY_EVENTS
from app.services.alerting_service import notify_incident
from app.services import posting_service, webhook_security_service
from app.services.publisher_bridge_service import (
    PermanentPublishError,
    PublishRequest,
    TransientPublishError,
    execute_publish_request_async,
    publisher_health_snapshot,
)

router = APIRouter(prefix="/publisher", tags=["publisher"])
logger = structlog.get_logger()


class PublishCallbackBody(BaseModel):
    post_id: str = Field(..., min_length=8, max_length=100)
    content_id: str | None = Field(None, min_length=8, max_length=100)
    state: str = Field(..., min_length=4, max_length=32, description="confirmed|failed")
    external_post_id: str | None = Field(None, max_length=255)
    permalink_url: str | None = Field(None, max_length=3000)
    video_url: str | None = Field(None, max_length=3000)
    error: str | None = Field(None, max_length=1000)
    event_id: str | None = Field(None, max_length=255)


def _require_publisher_secret(request: Request) -> None:
    expected = (settings.REVENUE_LOOP_PUBLISHER_WEBHOOK_SECRET or "").strip()
    if not expected:
        return
    got = request.headers.get("x-automation-publisher-secret") or ""
    if got != expected:
        WEBHOOK_SECURITY_EVENTS.labels(source="publisher_callback", result="rejected_secret").inc()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Automation-Publisher-Secret",
        )
    WEBHOOK_SECURITY_EVENTS.labels(source="publisher_callback", result="accepted_secret").inc()


@router.post("/execute")
async def post_publisher_execute(
    request: Request,
    body: PublishRequest,
    session: AsyncSession = Depends(get_db),
):
    """
    Minimal contract endpoint for real publisher handoff.

    Current implementation returns deterministic simulated publish output so
    posting_service can run in real-webhook mode immediately.
    """
    _require_publisher_secret(request)
    if body.event != "publish_short_form":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported event")
    try:
        out = await execute_publish_request_async(session, body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except PermanentPublishError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except TransientPublishError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    logger.info(
        "publisher_execute_complete",
        platform=body.platform,
        content_id=body.content_id,
        post_id=body.post_id,
    )
    return out.model_dump()


@router.get("/health")
async def get_publisher_health(
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    _require_publisher_secret(request)
    # Provide richer status for buffer provider by checking dashboard config.
    snap = publisher_health_snapshot()
    try:
        from app.services.provider_registry import get_provider_status

        if snap.get("provider") == "buffer":
            snap["provider_status"] = await get_provider_status(session, "buffer")
    except Exception:
        pass
    return snap


@router.post("/callback")
async def post_publisher_callback(
    request: Request,
    body: PublishCallbackBody,
):
    """
    External publisher callback for definitive publish outcome.
    This endpoint is the source of truth for transitioning publish_pending rows.
    """
    _require_publisher_secret(request)
    payload_for_signing = body.model_dump_json()
    source_event_id = body.event_id or f"{body.post_id}:{body.state}"
    idem = webhook_security_service.build_event_idempotency_key(
        source_system="publisher_callback",
        event_id=source_event_id,
        payload=payload_for_signing,
    )
    with SyncSessionLocal() as db:
        existing = db.scalar(
            select(ExternalEventReceipt).where(ExternalEventReceipt.idempotency_key == idem).limit(1)
        )
        if existing is not None:
            WEBHOOK_SECURITY_EVENTS.labels(source="publisher_callback", result="duplicate").inc()
            return {"ok": True, "duplicate": True}

        try:
            item = posting_service.apply_publish_callback(
                db,
                post_id=uuid.UUID(body.post_id),
                state=body.state,
                external_post_id=body.external_post_id,
                permalink_url=body.permalink_url,
                video_url=body.video_url,
                error=body.error,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        db.add(
            ExternalEventReceipt(
                id=uuid.uuid4(),
                source_system="publisher_callback",
                source_event_id=source_event_id[:255],
                idempotency_key=idem,
                signature_valid=True,
                payload_hash=webhook_security_service.payload_hash(payload_for_signing),
                status="accepted",
                payload=body.model_dump(mode="json"),
            )
        )
        db.commit()
    if body.state.strip().lower() == "failed":
        if settings.ALERTING_ENABLED:
            try:
                await notify_incident(
                    title="Publisher callback reported failed publish",
                    detail=(body.error or "publish failed without provider error")[:8000],
                    severity="warning",
                    source="publisher-callback",
                    dedup_key=f"publish_failed:{body.post_id}",
                    extra={"post_id": body.post_id, "event_id": body.event_id, "state": body.state},
                )
            except Exception as exc:
                logger.warning("publisher_callback_incident_notify_failed", error=str(exc))
    return {"ok": True, "duplicate": False, "content_id": str(item.id), "status": item.status}


"""Publisher bridge endpoint for revenue-loop real publish handoff."""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.deps import get_db
from app.services.publisher_bridge_service import (
    PermanentPublishError,
    PublishRequest,
    TransientPublishError,
    execute_publish_request_async,
    publisher_health_snapshot,
)

router = APIRouter(prefix="/publisher", tags=["publisher"])
logger = structlog.get_logger()


def _require_publisher_secret(request: Request) -> None:
    expected = (settings.REVENUE_LOOP_PUBLISHER_WEBHOOK_SECRET or "").strip()
    if not expected:
        return
    got = request.headers.get("x-automation-publisher-secret") or ""
    if got != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Automation-Publisher-Secret",
        )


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


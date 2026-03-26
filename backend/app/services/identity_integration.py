"""Integration hooks: leads, monetization, analytics, and AI sales agent fan-out."""

from __future__ import annotations

import uuid
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.subscriber import Subscriber
from app.services import segmentation_engine
from app.services.unified_identity_service import ingest_event, resolve_or_create_from_identities

logger = structlog.get_logger()


async def sync_subscriber_lead(session: AsyncSession, subscriber: Subscriber) -> uuid.UUID:
    """Called after email/SMS capture to upsert unified identity + subscriber link."""
    identities: list[tuple[str, str]] = [("email", subscriber.email)]
    if subscriber.phone:
        identities.append(("phone", subscriber.phone))
    identities.append(("subscriber_id", str(subscriber.id)))

    u = await resolve_or_create_from_identities(
        session,
        identities,
        acquisition_source=subscriber.source or "email_capture",
        acquisition_path="content" if subscriber.source_post_id else "funnel",
        niche_id=subscriber.niche_id,
    )
    u.subscriber_id = subscriber.id
    u.primary_email = subscriber.email
    if subscriber.phone:
        u.primary_phone = subscriber.phone

    await ingest_event(
        session,
        unified_user_id=u.id,
        identities=[],
        event_type="lead_captured",
        occurred_at=None,
        session_id=None,
        channel="email",
        payload={
            "subscriber_id": str(subscriber.id),
            "landing_page_id": str(subscriber.source_landing_page_id)
            if subscriber.source_landing_page_id
            else None,
            "post_id": str(subscriber.source_post_id) if subscriber.source_post_id else None,
        },
    )
    await segmentation_engine.refresh_segments_for_user(session, u.id)
    await emit_analytics_pipeline_event(
        u.id,
        "lead_captured",
        {"subscriber_id": str(subscriber.id), "source": subscriber.source},
    )
    await notify_ai_sales_agent(
        u.id,
        "lead_captured",
        {"email": subscriber.email, "niche_id": str(subscriber.niche_id) if subscriber.niche_id else None},
    )
    logger.info("identity_synced_from_subscriber", unified_user_id=str(u.id), subscriber_id=str(subscriber.id))
    return u.id


async def on_revenue_event_attributed(
    session: AsyncSession,
    *,
    revenue_event_id: uuid.UUID,
    unified_user_id: uuid.UUID,
) -> None:
    from app.services.ltv_user_service import attach_revenue_event_to_user

    await attach_revenue_event_to_user(
        session,
        revenue_event_id=revenue_event_id,
        unified_user_id=unified_user_id,
    )
    await segmentation_engine.refresh_segments_for_user(session, unified_user_id)


async def emit_analytics_pipeline_event(
    unified_user_id: uuid.UUID,
    event_name: str,
    properties: dict[str, Any],
) -> None:
    """Structured log sink for warehouse/ELT; replace with queue/webhook as needed."""
    logger.info(
        "analytics_pipeline_event",
        unified_user_id=str(unified_user_id),
        event=event_name,
        properties=properties,
    )


async def notify_ai_sales_agent(
    unified_user_id: uuid.UUID,
    signal: str,
    context: dict[str, Any],
) -> None:
    """Stub for AI sales agent — wire to your agent HTTP/gRPC endpoint."""
    logger.info(
        "ai_sales_agent_signal",
        unified_user_id=str(unified_user_id),
        signal=signal,
        context=context,
    )

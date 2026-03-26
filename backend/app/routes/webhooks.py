import structlog
from fastapi import APIRouter, HTTPException, Request, status

from app.config import settings
from app.database import AsyncSessionLocal
from app.limiter import limiter
from app.metrics_business import STRIPE_WEBHOOK_DUPLICATES
from app.services.alerting_service import notify_incident
from app.services.stripe_idempotency import try_claim_stripe_event
from app.services.stripe_webhook_service import process_stripe_event

logger = structlog.get_logger()

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _stripe_event_to_dict(event) -> dict:
    if isinstance(event, dict):
        return event
    to_d = getattr(event, "to_dict_recursive", None)
    if callable(to_d):
        return to_d()
    to_d2 = getattr(event, "to_dict", None)
    if callable(to_d2):
        return to_d2()
    try:
        return dict(event)
    except Exception:
        return {}


@router.post("/stripe")
@limiter.limit(settings.RATE_LIMIT_WEBHOOK_STRIPE)
async def stripe_webhook(request: Request):
    if not settings.STRIPE_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="STRIPE_WEBHOOK_SECRET is not configured",
        )
    try:
        import stripe
        from stripe.error import SignatureVerificationError
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="stripe package not available",
        )

    payload = await request.body()
    sig = request.headers.get("stripe-signature")
    if not sig:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing Stripe-Signature header",
        )

    stripe.api_key = settings.STRIPE_SECRET_KEY or ""
    try:
        event = stripe.Webhook.construct_event(
            payload, sig, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid payload: {e}",
        ) from e
    except SignatureVerificationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid signature",
        ) from e

    event_dict = _stripe_event_to_dict(event)
    eid = event_dict.get("id") or ""

    if settings.EVENT_SCHEMA_VALIDATION_ENABLED:
        from app.event_schemas.registry import validation_errors

        schema_errs = validation_errors("creator_ops.stripe.webhook_envelope", event_dict)
        if schema_errs:
            logger.warning(
                "stripe_webhook_envelope_schema_mismatch",
                stripe_event_id=eid,
                errors=schema_errs,
            )

    async with AsyncSessionLocal() as session:
        if not await try_claim_stripe_event(session, eid):
            STRIPE_WEBHOOK_DUPLICATES.inc()
            logger.info("stripe_webhook_duplicate", stripe_event_id=eid)
            return {"received": True, "duplicate": True, "stripe_event_id": eid}

        try:
            result = await process_stripe_event(session, event_dict)
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.exception(
                "stripe_webhook_processing_failed",
                stripe_event_id=eid,
                event_type=event_dict.get("type"),
            )
            if settings.ALERTING_ENABLED:
                try:
                    await notify_incident(
                        title=f"Stripe webhook failed: {type(e).__name__}",
                        detail=str(e)[:8000],
                        severity="error",
                        source="stripe-webhook",
                        dedup_key=f"stripe:{eid}:{type(e).__name__}",
                        extra={
                            "stripe_event_id": eid,
                            "event_type": event_dict.get("type"),
                        },
                    )
                except Exception as alert_err:
                    logger.warning("incident_notify_failed", error=str(alert_err))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Stripe event processing failed",
            ) from e

    logger.info(
        "stripe_webhook_processed",
        event_type=event_dict.get("type"),
        handled=result.get("handled"),
    )
    return {"received": True, **result}

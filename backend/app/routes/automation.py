"""Automation policy + autonomous revenue loop API."""

from __future__ import annotations

import uuid

import structlog
from celery import chain
from stripe import SignatureVerificationError
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import SyncSessionLocal
from app.deps import get_db, require_role
from app.models.audit_log import AuditLog
from app.models.revenue_loop import ContentItem
from app.models.user import User
from app.services.automation_policy_service import get_master_policy, set_master_policy
from app.services import revenue_loop_attribution_service, revenue_loop_dev_service, stripe_service
from app.tasks.revenue_loop_tasks import (
    evaluate_all_content_task,
    generate_and_store_content_task,
    post_scheduled_content_task,
    promote_winners_task,
    update_metrics_task,
)

router = APIRouter(prefix="/automation", tags=["automation"])
logger = structlog.get_logger()


def _automation_dev_routes_enabled() -> bool:
    return bool(settings.AUTOMATION_DEV_ROUTES_ENABLED or settings.DEBUG)


def _require_automation_dev_routes() -> None:
    if not _automation_dev_routes_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")


def _require_automation_webhook_secret(request: Request) -> None:
    secret = (settings.AUTOMATION_ATTRIBUTION_WEBHOOK_SECRET or "").strip()
    if not secret:
        return
    got = request.headers.get("x-automation-webhook-secret") or ""
    if got != secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Automation-Webhook-Secret",
        )


class ConversionWebhookBody(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=500)
    content_id: uuid.UUID
    post_id: uuid.UUID
    offer_id: uuid.UUID | None = None
    extra: dict | None = None


class RevenueWebhookBody(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=500)
    content_id: uuid.UUID
    post_id: uuid.UUID
    offer_id: uuid.UUID | None = None
    amount_cents: int = Field(..., ge=0)
    currency: str = "USD"


class CheckoutCreateBody(BaseModel):
    content_id: uuid.UUID
    post_id: uuid.UUID
    amount_cents: int = Field(..., ge=50, le=999_999_999)
    offer_id: uuid.UUID | None = None


def _stripe_secret_key_diags(sk: str) -> dict:
    """Length + format hints for local debugging (no secret value)."""
    n = len(sk)
    ok_prefix = sk.startswith(("sk_test_", "sk_live_", "rk_test_", "rk_live_"))
    placeholder = "..." in sk or sk in ("sk_test_...", "sk_live_...", "rk_test_...", "rk_live_...")
    # Match scripts/stripe_preflight.py
    min_len = 50
    return {
        "char_count": n,
        "has_recognized_prefix": ok_prefix,
        "placeholder_suspected": placeholder,
        "meets_min_length_for_listener": n >= min_len,
        "min_length_required": min_len,
    }


def _stripe_secret_usable_for_listener(sk: str) -> bool:
    d = _stripe_secret_key_diags(sk)
    return bool(
        d["has_recognized_prefix"]
        and not d["placeholder_suspected"]
        and d["meets_min_length_for_listener"]
    )


@router.get("/debug/stripe-status")
async def get_stripe_debug_status():
    """
    Non-secret Stripe readiness for local verification (safe booleans + URLs only).
    """
    sk = (settings.STRIPE_SECRET_KEY or "").strip()
    wh = (settings.STRIPE_WEBHOOK_SECRET or "").strip()
    dev = _automation_dev_routes_enabled()
    webhook_url = f"{settings.PUBLIC_API_BASE_URL.rstrip('/')}/api/automation/webhooks/stripe"
    sk_diag = _stripe_secret_key_diags(sk)
    wh_len = len(wh)
    return {
        "stripe_secret_loaded": bool(sk),
        "stripe_webhook_secret_loaded": bool(wh),
        "stripe_secret_key": sk_diag,
        "stripe_webhook_secret_char_count": wh_len,
        "webhook_url_expected": webhook_url,
        "public_api_base_url": settings.PUBLIC_API_BASE_URL.rstrip("/"),
        "frontend_public_url": settings.FRONTEND_PUBLIC_URL.rstrip("/"),
        "automation_stripe_webhook_url": webhook_url,
        "automation_checkout_create_path": "/api/automation/checkout/create",
        "automation_dev_create_test_checkout_path": "/api/automation/dev/create-test-checkout",
        "automation_dev_routes_enabled": dev,
        "local_proof_ready": bool(sk and wh and dev and _stripe_secret_usable_for_listener(sk)),
        "stripe_listener": {
            "compose_service": "stripe-listener",
            "image": "stripe/stripe-cli:latest",
            "stripe_auth_env_in_container": "STRIPE_API_KEY",
            "host_env_interpolated_by_compose": "STRIPE_SECRET_KEY",
            "forward_command": "listen --forward-to http://api:8000/api/automation/webhooks/stripe",
            "notes": (
                "Compose sets STRIPE_API_KEY from ${STRIPE_SECRET_KEY} when the container is created; "
                "same repo-root .env as the api service. Verify char_count above — Stripe CLI rejects "
                "keys shorter than 12 characters."
            ),
        },
        "stripe_listener_docker_hint": (
            "docker compose --profile stripe up -d stripe-listener  "
            "(forwards to http://api:8000/api/automation/webhooks/stripe inside Compose network)"
        ),
        "stripe_cli_forward_hint": (
            "stripe listen --forward-to "
            f"{settings.PUBLIC_API_BASE_URL.rstrip('/')}/api/automation/webhooks/stripe"
        ),
    }


@router.get("/policy")
async def get_automation_policy(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    policy = await get_master_policy(session)
    return {"policy": policy}


@router.put("/policy")
async def put_automation_policy(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin")),
    body: dict = Body(...),
):
    policy = await set_master_policy(session, body)
    return {"ok": True, "policy": policy}


@router.get("/status")
async def get_automation_status(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    policy = await get_master_policy(session)
    last = (
        await session.execute(
            select(AuditLog)
            .where(AuditLog.action == "intelligent_ops_cycle")
            .order_by(desc(AuditLog.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    last_summary = None
    if last is not None:
        last_summary = {
            "id": str(last.id),
            "created_at": last.created_at.isoformat() if last.created_at else None,
            "details": last.details,
        }

    total = await session.scalar(select(func.count(ContentItem.id))) or 0
    by_status = {}
    for st in ("draft", "posted", "winner", "loser"):
        c = await session.scalar(
            select(func.count(ContentItem.id)).where(ContentItem.status == st)
        )
        by_status[st] = int(c or 0)
    ads_ready = await session.scalar(
        select(func.count(ContentItem.id)).where(ContentItem.ready_for_ads.is_(True))
    )

    return {
        "policy": policy,
        "last_cycle": last_summary,
        "revenue_loop": {
            "content_items_total": int(total),
            "by_status": by_status,
            "ready_for_ads": int(ads_ready or 0),
        },
    }


@router.post("/run-cycle")
async def post_run_cycle(
    _: User = Depends(require_role("owner", "admin")),
):
    """
    Queue the full autonomous loop in order: generate (3) → post → metrics → evaluate → promote.
    """
    try:
        async_result = chain(
            generate_and_store_content_task.si(3),
            post_scheduled_content_task.si(),
            update_metrics_task.si(),
            evaluate_all_content_task.si(),
            promote_winners_task.si(),
        ).apply_async()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Celery unavailable: {e}",
        ) from e
    return {
        "ok": True,
        "chain_id": async_result.id,
        "message": "Revenue loop chain queued (generate → post → metrics → evaluate → promote)",
    }


@router.get("/winners")
async def get_automation_winners(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    rows = (
        await session.execute(
            select(ContentItem)
            .where(ContentItem.status == "winner")
            .order_by(ContentItem.updated_at.desc())
            .limit(100)
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": str(r.id),
                "platform": r.platform,
                "caption": r.caption[:500],
                "bitly_link": r.bitly_link,
                "video_url": r.video_url,
                "views": r.views,
                "likes": r.likes,
                "comments": r.comments,
                "attributed_clicks": r.attributed_clicks,
                "attributed_conversions": r.attributed_conversions,
                "revenue_cents": r.revenue_cents,
                "cost_cents": r.cost_cents,
                "profit_cents": int(r.revenue_cents) - int(r.cost_cents),
                "ready_for_ads": r.ready_for_ads,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
        "count": len(rows),
    }


@router.get("/track/redirect/{content_id}/{post_id}")
async def track_redirect(
    content_id: uuid.UUID,
    post_id: uuid.UUID,
    request: Request,
    amount_cents: int | None = Query(
        None,
        ge=50,
        le=999_999_999,
        description="Checkout amount in cents (defaults to STRIPE_CHECKOUT_DEFAULT_AMOUNT_CENTS)",
    ),
    offer_id: uuid.UUID | None = Query(None, description="Optional offer id in Stripe metadata"),
):
    """Public: record rl_clicks, then redirect to Stripe Checkout (if configured) or frontend."""
    referrer = request.headers.get("referer")
    with SyncSessionLocal() as session:
        try:
            revenue_loop_attribution_service.record_click(
                session,
                content_id=content_id,
                post_id=post_id,
                referrer=referrer,
            )
            session.commit()
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e

    if (settings.STRIPE_SECRET_KEY or "").strip():
        try:
            cents = int(amount_cents) if amount_cents is not None else settings.STRIPE_CHECKOUT_DEFAULT_AMOUNT_CENTS
            checkout_url, _checkout_session_id = stripe_service.create_checkout_session(
                content_id=content_id,
                post_id=post_id,
                amount_cents=cents,
                offer_id=offer_id,
            )
            return RedirectResponse(url=checkout_url, status_code=302)
        except Exception as exc:
            logger.warning(
                "stripe_checkout_redirect_failed",
                content_id=str(content_id),
                post_id=str(post_id),
                error=str(exc),
            )

    dest = settings.FRONTEND_PUBLIC_URL.rstrip("/") + "/"
    return RedirectResponse(url=dest, status_code=302)


@router.post("/checkout/create")
async def post_checkout_create(
    body: CheckoutCreateBody,
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    """Create a Stripe Checkout Session; returns hosted checkout URL."""
    try:
        checkout_url, checkout_session_id = stripe_service.create_checkout_session(
            content_id=body.content_id,
            post_id=body.post_id,
            amount_cents=body.amount_cents,
            offer_id=body.offer_id,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except Exception as e:
        logger.exception("stripe_checkout_create_failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Stripe error: {e}",
        ) from e
    return {"checkout_url": checkout_url, "checkout_session_id": checkout_session_id}


@router.post("/dev/create-test-checkout")
async def post_dev_create_test_checkout(
    amount_cents: int = Query(1000, ge=50, le=999_999_999),
    offer_id: uuid.UUID | None = Query(None),
    _: User = Depends(require_role("owner", "admin")),
):
    """
    Dev only: create posted content + post rows, then a real Stripe Checkout Session.
    Enable with AUTOMATION_DEV_ROUTES_ENABLED=true or DEBUG=true.
    """
    _require_automation_dev_routes()
    with SyncSessionLocal() as session:
        content_id, post_id = revenue_loop_dev_service.create_posted_content_for_stripe_proof(session)
        session.commit()
    try:
        checkout_url, checkout_session_id = stripe_service.create_checkout_session(
            content_id=content_id,
            post_id=post_id,
            amount_cents=amount_cents,
            offer_id=offer_id,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except Exception as e:
        logger.exception("dev_create_test_checkout_failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Stripe error: {e}",
        ) from e
    logger.info(
        "dev_test_checkout_created",
        content_id=str(content_id),
        post_id=str(post_id),
        checkout_session_id=checkout_session_id,
    )
    return {
        "content_id": str(content_id),
        "post_id": str(post_id),
        "amount_cents": amount_cents,
        "checkout_url": checkout_url,
        "checkout_session_id": checkout_session_id,
        "next_steps": [
            "Prefer: make stripe-proof (starts Docker stripe-listener, syncs whsec into .env, prints this URL).",
            "Or: make stripe-listen in another terminal, then ensure STRIPE_WEBHOOK_SECRET matches listener whsec.",
            "Open checkout_url; pay with test card 4242 4242 4242 4242.",
            f"Then GET {settings.PUBLIC_API_BASE_URL.rstrip('/')}/api/automation/profit-summary (auth) for totals.",
        ],
    }


@router.post("/webhooks/stripe")
async def post_automation_stripe_webhook(request: Request):
    """
    Stripe webhook for verified-loop Checkout (verify signature).
    Configure this URL in Stripe Dashboard or use Stripe CLI forward.
    """
    payload = await request.body()
    sig = request.headers.get("stripe-signature")
    try:
        event_dict = stripe_service.verify_webhook_signature(payload, sig)
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except SignatureVerificationError as e:
        logger.warning("stripe_signature_invalid", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Stripe signature",
        ) from e

    with SyncSessionLocal() as session:
        result = stripe_service.process_automation_stripe_webhook(session, event_dict)
        session.commit()
    return {"received": True, **result}


@router.post("/webhooks/conversion")
async def post_conversion_webhook(
    request: Request,
    body: ConversionWebhookBody,
):
    _require_automation_webhook_secret(request)
    with SyncSessionLocal() as session:
        try:
            conv, created = revenue_loop_attribution_service.ingest_conversion(
                session,
                idempotency_key=body.idempotency_key,
                content_id=body.content_id,
                post_id=body.post_id,
                offer_id=body.offer_id,
                extra=body.extra,
            )
            conv_id = conv.id
            session.commit()
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return {"ok": True, "conversion_id": str(conv_id), "created": created}


@router.post("/webhooks/revenue")
async def post_revenue_webhook(
    request: Request,
    body: RevenueWebhookBody,
):
    _require_automation_webhook_secret(request)
    with SyncSessionLocal() as session:
        try:
            rev, created = revenue_loop_attribution_service.ingest_revenue_event(
                session,
                idempotency_key=body.idempotency_key,
                content_id=body.content_id,
                post_id=body.post_id,
                offer_id=body.offer_id,
                amount_cents=body.amount_cents,
                currency=body.currency,
            )
            rev_id = rev.id
            session.commit()
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return {"ok": True, "revenue_event_id": str(rev_id), "created": created}


@router.get("/profit-summary")
async def get_profit_summary(
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    with SyncSessionLocal() as session:
        totals = revenue_loop_attribution_service.profit_summary_totals(session)
    return {"totals": totals}


@router.get("/revenue-winners")
async def get_revenue_winners(
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    with SyncSessionLocal() as session:
        rows = revenue_loop_attribution_service.revenue_winners_rows(session, limit=100)
    return {
        "items": [
            {
                "id": str(r.id),
                "platform": r.platform,
                "status": r.status,
                "attributed_clicks": r.attributed_clicks,
                "attributed_conversions": r.attributed_conversions,
                "revenue_cents": r.revenue_cents,
                "cost_cents": r.cost_cents,
                "profit_cents": int(r.revenue_cents) - int(r.cost_cents),
                "bitly_link": r.bitly_link,
            }
            for r in rows
        ],
        "count": len(rows),
    }

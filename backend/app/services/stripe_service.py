"""Stripe Checkout for verified revenue loop (real payments → rl_conversions / rl_revenue_events)."""

from __future__ import annotations

import uuid
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.canonical_attribution import CheckoutSession
from app.services import decision_service, revenue_loop_attribution_service

logger = structlog.get_logger()


def _require_stripe_secret_key() -> None:
    if not (settings.STRIPE_SECRET_KEY or "").strip():
        raise RuntimeError("STRIPE_SECRET_KEY is not configured")


def _require_stripe_webhook_verify() -> None:
    if not (settings.STRIPE_SECRET_KEY or "").strip():
        raise RuntimeError("STRIPE_SECRET_KEY is not configured")
    if not (settings.STRIPE_WEBHOOK_SECRET or "").strip():
        raise RuntimeError("STRIPE_WEBHOOK_SECRET is not configured")


def create_checkout_session(
    *,
    content_id: uuid.UUID,
    post_id: uuid.UUID,
    amount_cents: int,
    offer_id: uuid.UUID | None = None,
    account_id: uuid.UUID | None = None,
    product_name: str | None = None,
    utm_source: str | None = None,
    utm_campaign: str | None = None,
    extra_metadata: dict[str, str] | None = None,
) -> tuple[str, str]:
    """
    Create a Stripe Checkout Session (mode=payment).
    Returns (hosted checkout URL, Stripe Checkout Session id).
    """
    _require_stripe_secret_key()
    import stripe

    stripe.api_key = settings.STRIPE_SECRET_KEY

    metadata: dict[str, str] = {
        "content_id": str(content_id),
        "post_id": str(post_id),
    }
    if offer_id is not None:
        metadata["offer_id"] = str(offer_id)
    if account_id is not None:
        metadata["account_id"] = str(account_id)
    if product_name:
        metadata["product_name"] = product_name[:450]
    if utm_source:
        metadata["utm_source"] = utm_source[:450]
    if utm_campaign:
        metadata["utm_campaign"] = utm_campaign[:450]
    if extra_metadata:
        for k, v in list(extra_metadata.items())[:20]:
            if v is not None and str(v).strip():
                metadata[str(k)[:40]] = str(v)[:450]

    base_success = settings.STRIPE_SUCCESS_URL.rstrip("/")
    if "{CHECKOUT_SESSION_ID}" in base_success:
        success_url = base_success
    else:
        success_url = f"{base_success}?session_id={{CHECKOUT_SESSION_ID}}"

    session = stripe.checkout.Session.create(
        mode="payment",
        line_items=[
            {
                "price_data": {
                    "currency": "usd",
                    "unit_amount": int(amount_cents),
                    "product_data": {
                        "name": (product_name or "Creator Ops checkout")[:120],
                    },
                },
                "quantity": 1,
            }
        ],
        success_url=success_url,
        cancel_url=settings.STRIPE_CANCEL_URL.rstrip("/"),
        metadata=metadata,
    )
    url = session.url
    sid = str(getattr(session, "id", "") or "")
    if not url:
        raise RuntimeError("Stripe Checkout Session missing url")
    if not sid:
        raise RuntimeError("Stripe Checkout Session missing id")
    logger.info(
        "stripe_checkout_created",
        content_id=str(content_id),
        post_id=str(post_id),
        amount_cents=amount_cents,
        checkout_session_id=sid,
    )
    return url, sid


def verify_webhook_signature(payload: bytes, sig_header: str | None) -> dict[str, Any]:
    """Verify Stripe-Signature and return the event dict. Raises on failure."""
    _require_stripe_webhook_verify()
    import stripe

    stripe.api_key = settings.STRIPE_SECRET_KEY or ""
    event = stripe.Webhook.construct_event(
        payload, sig_header or "", settings.STRIPE_WEBHOOK_SECRET
    )
    if isinstance(event, dict):
        return event
    to_d = getattr(event, "to_dict_recursive", None)
    if callable(to_d):
        return to_d()
    to_d2 = getattr(event, "to_dict", None)
    if callable(to_d2):
        return to_d2()
    return dict(event)


def _payment_intent_id(obj: dict[str, Any]) -> str | None:
    pi = obj.get("payment_intent")
    if pi is None:
        return None
    if isinstance(pi, dict):
        return str(pi.get("id") or "")
    return str(pi)


def _idempotency_stripe_id(obj: dict[str, Any]) -> str | None:
    """Prefer payment_intent; fall back to Checkout Session id for idempotency keys."""
    pi = _payment_intent_id(obj)
    if pi:
        return pi
    cs = obj.get("id")
    return str(cs) if cs else None


def handle_checkout_completed(session: Session, event_dict: dict[str, Any]) -> dict[str, Any]:
    """
    Process checkout.session.completed: idempotent conversion + revenue, refresh, evaluate, promote.
    """
    etype = event_dict.get("type")
    if etype != "checkout.session.completed":
        return {"handled": False, "reason": "event_type_not_handled", "type": etype}

    obj = event_dict.get("data", {}).get("object") or {}
    if not obj:
        return {"handled": False, "reason": "missing_object"}

    payment_intent = _payment_intent_id(obj)
    stripe_row_id = _idempotency_stripe_id(obj)
    if not stripe_row_id:
        logger.warning("stripe_checkout_missing_stripe_ids", session_id=obj.get("id"))
        return {"handled": False, "reason": "missing_payment_intent_or_session_id"}

    amount_total = obj.get("amount_total")
    if amount_total is None:
        return {"handled": False, "reason": "missing_amount_total"}

    amount_cents = int(amount_total)
    meta = obj.get("metadata") or {}
    checkout_provider_session_id = str(obj.get("id") or "")
    content_s = meta.get("content_id")
    post_s = meta.get("post_id")
    offer_s = meta.get("offer_id")
    redirect_event_s = meta.get("redirect_event_id")

    if not content_s or not post_s:
        logger.warning(
            "stripe_checkout_missing_metadata",
            stripe_row_id=stripe_row_id,
            metadata_keys=list(meta.keys()),
        )
        return {"handled": False, "reason": "missing_content_or_post_metadata"}

    content_id = uuid.UUID(str(content_s))
    post_id = uuid.UUID(str(post_s))
    offer_id = uuid.UUID(str(offer_s)) if offer_s else None
    redirect_event_id = uuid.UUID(str(redirect_event_s)) if redirect_event_s else None

    checkout_session = None
    checkout_session_id = None
    if checkout_provider_session_id:
        checkout_session = session.scalar(
            select(CheckoutSession).where(
                CheckoutSession.provider == "stripe",
                CheckoutSession.provider_session_id == checkout_provider_session_id,
            )
        )
    if checkout_session is not None:
        checkout_session.status = "completed"
        checkout_session_id = checkout_session.id

    conv_key = f"stripe:conv:{stripe_row_id}"
    rev_key = f"stripe:rev:{stripe_row_id}"
    extra = {
        "stripe_checkout_session_id": obj.get("id"),
        "stripe_payment_intent": payment_intent,
        "source": "stripe_checkout",
    }

    conv, conv_created = revenue_loop_attribution_service.ingest_conversion(
        session,
        idempotency_key=conv_key,
        content_id=content_id,
        post_id=post_id,
        offer_id=offer_id,
        extra=extra,
        external_txn_id=stripe_row_id,
        channel_account_id=uuid.UUID(str(meta["account_id"])) if meta.get("account_id") else None,
        redirect_event_id=redirect_event_id,
        checkout_session_id=checkout_session_id,
    )
    if conv_created:
        logger.info(
            "stripe_conversion_created",
            content_id=str(content_id),
            stripe_id=stripe_row_id,
            conversion_id=str(conv.id),
        )
    else:
        logger.info(
            "stripe_idempotent_skip",
            kind="conversion",
            idempotency_key=conv_key,
            stripe_id=stripe_row_id,
        )

    rev, rev_created = revenue_loop_attribution_service.ingest_revenue_event(
        session,
        idempotency_key=rev_key,
        content_id=content_id,
        post_id=post_id,
        offer_id=offer_id,
        amount_cents=amount_cents,
        currency=str(obj.get("currency") or "usd").upper(),
        external_txn_id=stripe_row_id,
        channel_account_id=uuid.UUID(str(meta["account_id"])) if meta.get("account_id") else None,
        redirect_event_id=redirect_event_id,
        checkout_session_id=checkout_session_id,
    )
    if conv_created:
        revenue_loop_attribution_service.record_canonical_event(
            session,
            event_type="conversion_recorded",
            source_system="stripe_webhook",
            source_event_id=str(event_dict.get("id") or ""),
            idempotency_key=f"canonical:conv:{stripe_row_id}",
            content_id=content_id,
            post_id=post_id,
            offer_id=offer_id,
            channel_account_id=uuid.UUID(str(meta["account_id"])) if meta.get("account_id") else None,
            redirect_event_id=redirect_event_id,
            checkout_session_id=checkout_session_id,
            conversion_id=conv.id,
            payload=extra,
        )
    if rev_created:
        revenue_loop_attribution_service.record_canonical_event(
            session,
            event_type="revenue_recorded",
            source_system="stripe_webhook",
            source_event_id=str(event_dict.get("id") or ""),
            idempotency_key=f"canonical:rev:{stripe_row_id}",
            content_id=content_id,
            post_id=post_id,
            offer_id=offer_id,
            channel_account_id=uuid.UUID(str(meta["account_id"])) if meta.get("account_id") else None,
            redirect_event_id=redirect_event_id,
            checkout_session_id=checkout_session_id,
            revenue_event_id=rev.id,
            payload={"amount_cents": amount_cents, "currency": str(obj.get("currency") or "usd").upper()},
        )
    if rev_created:
        logger.info(
            "stripe_revenue_created",
            content_id=str(content_id),
            stripe_id=stripe_row_id,
            amount_cents=amount_cents,
            revenue_event_id=str(rev.id),
        )
    else:
        logger.info(
            "stripe_idempotent_skip",
            kind="revenue",
            idempotency_key=rev_key,
            stripe_id=stripe_row_id,
        )

    if not conv_created and not rev_created:
        logger.info(
            "stripe_idempotent_skip",
            kind="checkout_session_replay",
            stripe_id=stripe_row_id,
        )
        return {
            "handled": True,
            "duplicate": True,
            "conversion_created": False,
            "revenue_created": False,
            "stripe_id": stripe_row_id,
            "payment_intent": payment_intent,
            "content_id": str(content_id),
        }

    revenue_loop_attribution_service.refresh_content_aggregates(session, content_id)

    try:
        decision_service.evaluate_content(session, content_id)
    except ValueError as exc:
        logger.warning("stripe_evaluate_skipped", content_id=str(content_id), error=str(exc))

    decision_service.promote_winners(session)

    return {
        "handled": True,
        "duplicate": False,
        "stripe_id": stripe_row_id,
        "payment_intent": payment_intent,
        "conversion_created": conv_created,
        "revenue_created": rev_created,
        "content_id": str(content_id),
    }


def process_automation_stripe_webhook(session: Session, event_dict: dict[str, Any]) -> dict[str, Any]:
    """
    Entry point after signature verification (idempotency via stripe:conv/rev keys;
    prefers payment_intent, else Checkout Session id).
    """
    eid = str(event_dict.get("id") or "")
    logger.info(
        "stripe_webhook_received",
        stripe_event_id=eid,
        event_type=event_dict.get("type"),
    )

    if event_dict.get("type") == "checkout.session.completed":
        return handle_checkout_completed(session, event_dict)

    return {"received": True, "handled": False, "type": event_dict.get("type")}

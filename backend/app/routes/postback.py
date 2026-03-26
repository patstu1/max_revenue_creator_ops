"""Affiliate postback webhook handlers for conversion tracking.

Receives postbacks from affiliate networks (ClickBank, Impact, Rakuten, etc.)
and records conversions/revenue events automatically.
"""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_async_session
from app.models.conversion_event import ConversionEvent
from app.models.revenue_event import RevenueEvent
from app.models.affiliate_link import AffiliateLink
from app.models.offer import Offer
from app.models.canonical_attribution import CanonicalAttributionEvent, ExternalEventReceipt
from app.config import settings
from app.metrics_business import WEBHOOK_SECURITY_EVENTS
from app.services import webhook_security_service

router = APIRouter(prefix="/api/postback", tags=["Postback"])


def _legacy_postback_canonical_payload(*, network: str, affiliate_link: AffiliateLink | None, amount: float, currency: str, source_event_id: str | None) -> dict:
    return {
        "network": network,
        "affiliate_link_id": str(affiliate_link.id) if affiliate_link else None,
        "amount": float(amount or 0),
        "currency": currency,
        "source_event_id": source_event_id,
    }


def _postback_canonical_event_type(base: str) -> str:
    if settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES:
        return base
    return f"legacy_{base}"


async def _verify_and_record_receipt(
    session: AsyncSession,
    request: Request,
    *,
    source_system: str,
    payload_for_signing: str,
    source_event_id: str | None,
    idempotency_hint: str | None = None,
) -> tuple[str, bool]:
    secret = (settings.POSTBACK_SHARED_SECRET or "").strip()
    ts = request.headers.get("x-webhook-timestamp")
    sig = request.headers.get("x-webhook-signature")
    ok, reason = webhook_security_service.verify_hmac_signature(
        secret=secret,
        timestamp=ts,
        signature=sig,
        payload=payload_for_signing,
        tolerance_seconds=int(settings.WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS),
    )
    if settings.WEBHOOK_VERIFY_STRICT and not ok:
        WEBHOOK_SECURITY_EVENTS.labels(source=source_system, result="rejected_signature").inc()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"webhook verification failed: {reason}",
        )
    WEBHOOK_SECURITY_EVENTS.labels(
        source=source_system,
        result="accepted_signature" if ok else "accepted_without_signature",
    ).inc()
    event_idempotency_key = webhook_security_service.build_event_idempotency_key(
        source_system=source_system,
        event_id=idempotency_hint or source_event_id,
        payload=payload_for_signing,
    )
    existing = (
        await session.execute(
            select(ExternalEventReceipt).where(ExternalEventReceipt.idempotency_key == event_idempotency_key)
        )
    ).scalar_one_or_none()
    if existing is not None:
        WEBHOOK_SECURITY_EVENTS.labels(source=source_system, result="duplicate").inc()
        return event_idempotency_key, True
    receipt = ExternalEventReceipt(
        id=uuid.uuid4(),
        source_system=source_system,
        source_event_id=(source_event_id or event_idempotency_key)[:255],
        idempotency_key=event_idempotency_key,
        signature_valid=bool(ok),
        payload_hash=webhook_security_service.payload_hash(payload_for_signing),
        status="accepted" if ok else "accepted_without_signature",
        payload={"reason": reason},
    )
    session.add(receipt)
    return event_idempotency_key, False


@router.get("/clickbank")
async def clickbank_postback(
    request: Request,
    cbreceipt: str = Query(..., description="ClickBank receipt ID"),
    cbpop: str | None = Query(None, description="ClickBank affiliate hop ID"),
    cbamount: float | None = Query(None, description="Sale amount"),
    cbdiscount: float | None = Query(None, description="Discount amount"),
    session: AsyncSession = Depends(get_async_session),
):
    """Handle ClickBank postback (Instant Notification Service)."""
    canonical_query = webhook_security_service.canonical_query_string(list(request.query_params.multi_items()))
    _idempotency_key, duplicate = await _verify_and_record_receipt(
        session,
        request,
        source_system="postback_clickbank",
        payload_for_signing=canonical_query,
        source_event_id=cbreceipt,
        idempotency_hint=cbreceipt,
    )
    if duplicate:
        return {"status": "duplicate", "receipt": cbreceipt, "amount_recorded": cbamount}

    # cbpop contains hop ID which maps to our affiliate link
    affiliate_link = None
    if cbpop:
        affiliate_link = (
            await session.execute(
                select(AffiliateLink).where(AffiliateLink.tracking_code == cbpop)
            )
        ).scalar_one_or_none()

    offer_id = None
    if affiliate_link:
        offer_id = affiliate_link.offer_id

    conversion = None
    if not settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES:
        conversion = ConversionEvent(
            id=uuid.uuid4(),
            affiliate_link_id=affiliate_link.id if affiliate_link else None,
            offer_id=offer_id,
            external_conversion_id=cbreceipt,
            revenue_amount=cbamount or 0,
            currency="USD",
            status="confirmed",
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(conversion)

    # Record revenue event
    if cbamount and cbamount > 0 and not settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES:
        revenue = RevenueEvent(
            id=uuid.uuid4(),
            conversion_id=conversion.id if conversion else None,
            affiliate_link_id=affiliate_link.id if affiliate_link else None,
            offer_id=offer_id,
            account_id=affiliate_link.account_id if affiliate_link else None,
            post_id=affiliate_link.post_id if affiliate_link else None,
            amount=cbamount,
            currency="USD",
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(revenue)
        if settings.LEGACY_DUAL_WRITE:
            session.add(
                CanonicalAttributionEvent(
                    id=uuid.uuid4(),
                    event_type=_postback_canonical_event_type("revenue_recorded"),
                    source_system="postback_clickbank",
                    source_event_id=str(cbreceipt),
                    idempotency_key=f"postback_clickbank:revenue:{revenue.id}",
                    offer_id=offer_id,
                    channel_account_id=affiliate_link.account_id if affiliate_link else None,
                    payload=_legacy_postback_canonical_payload(
                        network="clickbank",
                        affiliate_link=affiliate_link,
                        amount=float(cbamount or 0),
                        currency="USD",
                        source_event_id=cbreceipt,
                    ),
                )
            )
    if settings.LEGACY_DUAL_WRITE:
        session.add(
            CanonicalAttributionEvent(
                id=uuid.uuid4(),
                event_type=_postback_canonical_event_type("conversion_recorded"),
                source_system="postback_clickbank",
                source_event_id=str(cbreceipt),
                idempotency_key=f"postback_clickbank:conversion:{conversion.id if conversion else cbreceipt}",
                offer_id=offer_id,
                channel_account_id=affiliate_link.account_id if affiliate_link else None,
                payload=_legacy_postback_canonical_payload(
                    network="clickbank",
                    affiliate_link=affiliate_link,
                    amount=float(cbamount or 0),
                    currency="USD",
                    source_event_id=cbreceipt,
                ),
            )
        )
    if settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES and (cbamount and cbamount > 0):
        session.add(
            CanonicalAttributionEvent(
                id=uuid.uuid4(),
                event_type="revenue_recorded",
                source_system="postback_clickbank",
                source_event_id=str(cbreceipt),
                idempotency_key=f"postback_clickbank:canonical_revenue:{cbreceipt}",
                offer_id=offer_id,
                channel_account_id=affiliate_link.account_id if affiliate_link else None,
                payload=_legacy_postback_canonical_payload(
                    network="clickbank",
                    affiliate_link=affiliate_link,
                    amount=float(cbamount or 0),
                    currency="USD",
                    source_event_id=cbreceipt,
                ),
            )
        )

    await session.commit()

    return {"status": "ok", "receipt": cbreceipt, "amount_recorded": cbamount}


@router.get("/generic")
async def generic_postback(
    request: Request,
    click_id: str = Query(..., description="Click ID from affiliate link"),
    conversion_id: str | None = Query(None, description="External conversion ID"),
    amount: float | None = Query(None, description="Revenue amount"),
    payout: float | None = Query(None, description="Payout amount (for CPA)"),
    status: str = Query("confirmed", description="Conversion status"),
    currency: str = Query("USD", description="Currency"),
    session: AsyncSession = Depends(get_async_session),
):
    """Generic postback handler for networks supporting click ID tracking."""
    canonical_query = webhook_security_service.canonical_query_string(list(request.query_params.multi_items()))
    ev_id = conversion_id or click_id
    _idempotency_key, duplicate = await _verify_and_record_receipt(
        session,
        request,
        source_system="postback_generic",
        payload_for_signing=canonical_query,
        source_event_id=ev_id,
        idempotency_hint=ev_id,
    )
    if duplicate:
        return {"status": "duplicate", "click_id": click_id, "amount": amount or payout or 0, "currency": currency}

    # Find affiliate link by tracking code/click ID
    affiliate_link = (
        await session.execute(
            select(AffiliateLink).where(AffiliateLink.tracking_code == click_id)
        )
    ).scalar_one_or_none()

    offer_id = None
    if affiliate_link:
        offer_id = affiliate_link.offer_id

    # Record conversion
    conversion = None
    if not settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES:
        conversion = ConversionEvent(
            id=uuid.uuid4(),
            affiliate_link_id=affiliate_link.id if affiliate_link else None,
            offer_id=offer_id,
            external_conversion_id=conversion_id,
            revenue_amount=amount or payout or 0,
            currency=currency,
            status=status,
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(conversion)

    # Record revenue
    revenue_amount = amount or payout or 0
    if revenue_amount > 0 and not settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES:
        revenue = RevenueEvent(
            id=uuid.uuid4(),
            conversion_id=conversion.id if conversion else None,
            affiliate_link_id=affiliate_link.id if affiliate_link else None,
            offer_id=offer_id,
            account_id=affiliate_link.account_id if affiliate_link else None,
            post_id=affiliate_link.post_id if affiliate_link else None,
            amount=revenue_amount,
            currency=currency,
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(revenue)
        if settings.LEGACY_DUAL_WRITE:
            session.add(
                CanonicalAttributionEvent(
                    id=uuid.uuid4(),
                    event_type=_postback_canonical_event_type("revenue_recorded"),
                    source_system="postback_generic",
                    source_event_id=str(ev_id),
                    idempotency_key=f"postback_generic:revenue:{revenue.id}",
                    offer_id=offer_id,
                    channel_account_id=affiliate_link.account_id if affiliate_link else None,
                    payload=_legacy_postback_canonical_payload(
                        network="generic",
                        affiliate_link=affiliate_link,
                        amount=float(revenue_amount),
                        currency=currency,
                        source_event_id=ev_id,
                    ),
                )
            )
    if settings.LEGACY_DUAL_WRITE:
        session.add(
            CanonicalAttributionEvent(
                id=uuid.uuid4(),
                event_type=_postback_canonical_event_type("conversion_recorded"),
                source_system="postback_generic",
                source_event_id=str(ev_id),
                idempotency_key=f"postback_generic:conversion:{conversion.id if conversion else ev_id}",
                offer_id=offer_id,
                channel_account_id=affiliate_link.account_id if affiliate_link else None,
                payload=_legacy_postback_canonical_payload(
                    network="generic",
                    affiliate_link=affiliate_link,
                    amount=float(revenue_amount),
                    currency=currency,
                    source_event_id=ev_id,
                ),
            )
        )
    if settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES and revenue_amount > 0:
        session.add(
            CanonicalAttributionEvent(
                id=uuid.uuid4(),
                event_type="revenue_recorded",
                source_system="postback_generic",
                source_event_id=str(ev_id),
                idempotency_key=f"postback_generic:canonical_revenue:{ev_id}",
                offer_id=offer_id,
                channel_account_id=affiliate_link.account_id if affiliate_link else None,
                payload=_legacy_postback_canonical_payload(
                    network="generic",
                    affiliate_link=affiliate_link,
                    amount=float(revenue_amount),
                    currency=currency,
                    source_event_id=ev_id,
                ),
            )
        )

    await session.commit()

    return {
        "status": "recorded",
        "click_id": click_id,
        "amount": revenue_amount,
        "currency": currency,
    }


@router.post("/{network}")
async def postback_post_handler(
    network: str,
    request: Request,
    session: AsyncSession = Depends(get_async_session),
):
    """POST-based postback handler for networks that use POST."""
    raw_body = await request.body()
    body = await request.json() if request.headers.get("content-type") == "application/json" else {}
    form = await request.form() if not body else {}
    canonical_body = webhook_security_service.canonical_body_for_signing(raw_body)

    # Merge params
    params = {**dict(form), **body, **request.query_params}

    # Extract common fields
    click_id = params.get("click_id") or params.get("hop") or params.get("subid")
    amount = float(params.get("amount", 0) or params.get("sale_amount", 0) or params.get("payout", 0))
    conversion_id = params.get("conversion_id") or params.get("trans_id") or params.get("order_id")
    currency = params.get("currency", "USD")
    _idempotency_key, duplicate = await _verify_and_record_receipt(
        session,
        request,
        source_system=f"postback_{network}",
        payload_for_signing=canonical_body,
        source_event_id=str(conversion_id or click_id),
        idempotency_hint=str(conversion_id or click_id),
    )
    if duplicate:
        return {"status": "duplicate", "network": network, "amount": amount}

    if not click_id:
        raise HTTPException(status_code=400, detail="Missing click_id/hop/subid")

    # Find affiliate link
    affiliate_link = (
        await session.execute(
            select(AffiliateLink).where(AffiliateLink.tracking_code == str(click_id))
        )
    ).scalar_one_or_none()

    offer_id = affiliate_link.offer_id if affiliate_link else None

    # Record
    conv = None
    if not settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES:
        conv = ConversionEvent(
            id=uuid.uuid4(),
            affiliate_link_id=affiliate_link.id if affiliate_link else None,
            offer_id=offer_id,
            external_conversion_id=str(conversion_id) if conversion_id else None,
            revenue_amount=amount,
            currency=currency,
            status="confirmed",
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(conv)

    if amount > 0 and not settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES:
        rev = RevenueEvent(
            id=uuid.uuid4(),
            conversion_id=conv.id if conv else None,
            affiliate_link_id=affiliate_link.id if affiliate_link else None,
            offer_id=offer_id,
            account_id=affiliate_link.account_id if affiliate_link else None,
            post_id=affiliate_link.post_id if affiliate_link else None,
            amount=amount,
            currency=currency,
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(rev)
        if settings.LEGACY_DUAL_WRITE:
            session.add(
                CanonicalAttributionEvent(
                    id=uuid.uuid4(),
                    event_type=_postback_canonical_event_type("revenue_recorded"),
                    source_system=f"postback_{network}",
                    source_event_id=str(conversion_id or click_id),
                    idempotency_key=f"postback_{network}:revenue:{rev.id}",
                    offer_id=offer_id,
                    channel_account_id=affiliate_link.account_id if affiliate_link else None,
                    payload=_legacy_postback_canonical_payload(
                        network=network,
                        affiliate_link=affiliate_link,
                        amount=float(amount),
                        currency=currency,
                        source_event_id=str(conversion_id or click_id),
                    ),
                )
            )
    if settings.LEGACY_DUAL_WRITE:
        session.add(
            CanonicalAttributionEvent(
                id=uuid.uuid4(),
                event_type=_postback_canonical_event_type("conversion_recorded"),
                source_system=f"postback_{network}",
                source_event_id=str(conversion_id or click_id),
                idempotency_key=f"postback_{network}:conversion:{conv.id if conv else (conversion_id or click_id)}",
                offer_id=offer_id,
                channel_account_id=affiliate_link.account_id if affiliate_link else None,
                payload=_legacy_postback_canonical_payload(
                    network=network,
                    affiliate_link=affiliate_link,
                    amount=float(amount),
                    currency=currency,
                    source_event_id=str(conversion_id or click_id),
                ),
            )
        )
    if settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES and amount > 0:
        session.add(
            CanonicalAttributionEvent(
                id=uuid.uuid4(),
                event_type="revenue_recorded",
                source_system=f"postback_{network}",
                source_event_id=str(conversion_id or click_id),
                idempotency_key=f"postback_{network}:canonical_revenue:{conversion_id or click_id}",
                offer_id=offer_id,
                channel_account_id=affiliate_link.account_id if affiliate_link else None,
                payload=_legacy_postback_canonical_payload(
                    network=network,
                    affiliate_link=affiliate_link,
                    amount=float(amount),
                    currency=currency,
                    source_event_id=str(conversion_id or click_id),
                ),
            )
        )

    await session.commit()
    return {"status": "recorded", "network": network, "amount": amount}

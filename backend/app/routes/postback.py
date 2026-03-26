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

router = APIRouter(prefix="/api/postback", tags=["Postback"])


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

    # Record conversion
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
    if cbamount and cbamount > 0:
        revenue = RevenueEvent(
            id=uuid.uuid4(),
            conversion_id=conversion.id,
            affiliate_link_id=affiliate_link.id if affiliate_link else None,
            offer_id=offer_id,
            account_id=affiliate_link.account_id if affiliate_link else None,
            post_id=affiliate_link.post_id if affiliate_link else None,
            amount=cbamount,
            currency="USD",
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(revenue)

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
    if revenue_amount > 0:
        revenue = RevenueEvent(
            id=uuid.uuid4(),
            conversion_id=conversion.id,
            affiliate_link_id=affiliate_link.id if affiliate_link else None,
            offer_id=offer_id,
            account_id=affiliate_link.account_id if affiliate_link else None,
            post_id=affiliate_link.post_id if affiliate_link else None,
            amount=revenue_amount,
            currency=currency,
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(revenue)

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
    body = await request.json() if request.headers.get("content-type") == "application/json" else {}
    form = await request.form() if not body else {}

    # Merge params
    params = {**dict(form), **body, **request.query_params}

    # Extract common fields
    click_id = params.get("click_id") or params.get("hop") or params.get("subid")
    amount = float(params.get("amount", 0) or params.get("sale_amount", 0) or params.get("payout", 0))
    conversion_id = params.get("conversion_id") or params.get("trans_id") or params.get("order_id")
    currency = params.get("currency", "USD")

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

    if amount > 0:
        rev = RevenueEvent(
            id=uuid.uuid4(),
            conversion_id=conv.id,
            affiliate_link_id=affiliate_link.id if affiliate_link else None,
            offer_id=offer_id,
            account_id=affiliate_link.account_id if affiliate_link else None,
            post_id=affiliate_link.post_id if affiliate_link else None,
            amount=amount,
            currency=currency,
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(rev)

    await session.commit()
    return {"status": "recorded", "network": network, "amount": amount}

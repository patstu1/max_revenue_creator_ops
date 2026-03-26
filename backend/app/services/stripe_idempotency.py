"""Claim Stripe event ids so webhook handlers are idempotent."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.stripe_processed_event import StripeProcessedEvent


async def try_claim_stripe_event(session: AsyncSession, stripe_event_id: str) -> bool:
    """
    Insert claim row. Returns True if this is the first time we see this event id.
    Returns False if already processed (duplicate delivery).
    """
    if not stripe_event_id:
        return True
    session.add(StripeProcessedEvent(stripe_event_id=stripe_event_id))
    try:
        await session.flush()
        return True
    except IntegrityError:
        await session.rollback()
        return False

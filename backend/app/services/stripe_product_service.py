"""Stripe Product/Price creation and webhook-oriented helpers."""

from __future__ import annotations

from typing import Any

import structlog

from app.config import settings

logger = structlog.get_logger()


def _client():
    if not settings.STRIPE_SECRET_KEY:
        return None
    try:
        import stripe

        stripe.api_key = settings.STRIPE_SECRET_KEY
        return stripe
    except ImportError:
        logger.warning("stripe_sdk_missing")
        return None


def create_stripe_product_and_price(
    *,
    name: str,
    description: str | None,
    unit_amount_cents: int,
    currency: str = "usd",
    metadata: dict[str, str] | None = None,
) -> dict[str, Any]:
    stripe = _client()
    if stripe is None:
        return {"skipped": True, "reason": "stripe_not_configured"}

    prod = stripe.Product.create(
        name=name,
        description=description or "",
        metadata=metadata or {},
    )
    price = stripe.Price.create(
        product=prod.id,
        unit_amount=unit_amount_cents,
        currency=currency.lower(),
    )
    logger.info("stripe_product_created", product_id=prod.id, price_id=price.id)
    return {"stripe_product_id": prod.id, "stripe_price_id": price.id, "raw_product": prod, "raw_price": price}

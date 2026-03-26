"""Stripe webhook handling for product revenue attribution."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product_engine import Product
from app.services.product_metrics_service import record_metric_snapshot

logger = structlog.get_logger()

META_KEYS = ("creator_ops_product_id", "product_id")


def _product_id_from_metadata(meta: dict[str, Any] | None) -> uuid.UUID | None:
    if not meta:
        return None
    for k in META_KEYS:
        raw = meta.get(k)
        if raw:
            try:
                return uuid.UUID(str(raw))
            except ValueError:
                continue
    return None


async def _resolve_product_id(
    session: AsyncSession, stripe_product_id: str | None
) -> uuid.UUID | None:
    if not stripe_product_id:
        return None
    row = (
        await session.execute(
            select(Product.id).where(Product.stripe_product_id == stripe_product_id)
        )
    ).scalar_one_or_none()
    return row


async def process_stripe_event(session: AsyncSession, event: dict[str, Any]) -> dict[str, Any]:
    etype = event.get("type")
    obj = (event.get("data") or {}).get("object") or {}
    out: dict[str, Any] = {"type": etype, "handled": False}

    if etype == "checkout.session.completed":
        meta = obj.get("metadata") or {}
        pid = _product_id_from_metadata(meta)
        if pid is None:
            # Expanded line_items in webhook dashboard config, or match Stripe product id
            line_items = obj.get("line_items")
            if isinstance(line_items, dict):
                for li in line_items.get("data") or []:
                    price = li.get("price") or {}
                    spid = price.get("product")
                    if isinstance(spid, str):
                        pid = await _resolve_product_id(session, spid)
                        if pid:
                            break
        amount_total = obj.get("amount_total") or 0
        if pid and isinstance(amount_total, int) and amount_total > 0:
            today = date.today()
            await record_metric_snapshot(
                session,
                product_id=pid,
                period_start=today,
                period_end=today,
                conversions=1,
                revenue_cents=amount_total,
                refunds_cents=0,
                views=0,
                engagement_score=1.0,
                meta={"source": "stripe", "event": etype, "session_id": obj.get("id")},
            )
            out["handled"] = True
            out["product_id"] = str(pid)
            out["revenue_cents"] = amount_total
        return out

    if etype == "invoice.paid":
        meta = obj.get("metadata") or {}
        pid = _product_id_from_metadata(meta)
        sub = obj.get("subscription")
        if pid is None and isinstance(sub, dict):
            pid = _product_id_from_metadata(sub.get("metadata"))
        amount_paid = obj.get("amount_paid") or obj.get("total") or 0
        if pid and isinstance(amount_paid, int) and amount_paid > 0:
            today = date.today()
            await record_metric_snapshot(
                session,
                product_id=pid,
                period_start=today,
                period_end=today,
                conversions=1,
                revenue_cents=amount_paid,
                refunds_cents=0,
                views=0,
                engagement_score=1.0,
                meta={"source": "stripe", "event": etype, "invoice_id": obj.get("id")},
            )
            out["handled"] = True
            out["product_id"] = str(pid)
            out["revenue_cents"] = amount_paid
        return out

    if etype == "charge.refunded":
        meta = obj.get("metadata") or {}
        pid = _product_id_from_metadata(meta)
        refunded = obj.get("amount_refunded") or 0
        if pid and isinstance(refunded, int) and refunded > 0:
            today = date.today()
            await record_metric_snapshot(
                session,
                product_id=pid,
                period_start=today,
                period_end=today,
                conversions=0,
                revenue_cents=0,
                refunds_cents=refunded,
                views=0,
                engagement_score=0.0,
                meta={"source": "stripe", "event": etype, "charge_id": obj.get("id")},
            )
            out["handled"] = True
            out["product_id"] = str(pid)
            out["refunds_cents"] = refunded
        return out

    logger.info("stripe_webhook_unhandled", type=etype)
    return out

"""Attach upsells/downsells/order bumps to funnels with optional conditions."""

from __future__ import annotations

import uuid
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.avatar import Funnel
from app.models.product_engine import Product, Upsell

logger = structlog.get_logger()


async def attach_product_to_funnel(
    session: AsyncSession,
    *,
    funnel_id: uuid.UUID,
    target_product_id: uuid.UUID,
    upsell_kind: str = "upsell",
    source_product_id: uuid.UUID | None = None,
    order_bump: bool = False,
    priority: int = 0,
    conditions: dict[str, Any] | None = None,
) -> Upsell:
    f = await session.get(Funnel, funnel_id)
    if not f:
        raise ValueError("funnel_not_found")
    p = await session.get(Product, target_product_id)
    if not p:
        raise ValueError("product_not_found")

    cfg = dict(f.config or {})
    products = list(cfg.get("attached_product_ids") or [])
    if str(target_product_id) not in products:
        products.append(str(target_product_id))
    cfg["attached_product_ids"] = products
    f.config = cfg

    u = Upsell(
        id=uuid.uuid4(),
        funnel_id=funnel_id,
        source_product_id=source_product_id,
        target_product_id=target_product_id,
        upsell_kind=upsell_kind,
        priority=priority,
        conditions=conditions or {},
        order_bump=order_bump,
        stripe_price_id=p.stripe_default_price_id,
    )
    session.add(u)
    await session.flush()
    logger.info("upsell_attached", funnel_id=str(funnel_id), product_id=str(target_product_id))
    return u


async def list_upsells_for_funnel(
    session: AsyncSession, funnel_id: uuid.UUID
) -> list[Upsell]:
    q = await session.execute(
        select(Upsell)
        .where(Upsell.funnel_id == funnel_id, Upsell.is_active.is_(True))
        .order_by(Upsell.priority.desc())
    )
    return list(q.scalars().all())

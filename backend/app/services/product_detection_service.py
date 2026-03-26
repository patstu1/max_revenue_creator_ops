"""Detect winning funnels, topics, and LTV segments to trigger product opportunities."""

from __future__ import annotations

import uuid
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.avatar import Funnel
from app.models.product_engine import Product
from app.models.unified_identity import UserSegment, UnifiedUser

logger = structlog.get_logger()

FUNNEL_MIN_CR = 0.02
FUNNEL_MIN_REVENUE = 100.0


async def detect_winning_signals(session: AsyncSession) -> list[dict[str, Any]]:
    """Surface funnels and segments worth productizing."""
    funnels = (
        await session.execute(
            select(Funnel).where(
                Funnel.is_active.is_(True),
                Funnel.conversion_rate >= FUNNEL_MIN_CR,
                Funnel.revenue >= FUNNEL_MIN_REVENUE,
            )
        )
    ).scalars().all()

    out: list[dict[str, Any]] = []
    for f in funnels:
        out.append(
            {
                "kind": "funnel",
                "funnel_id": str(f.id),
                "name": f.name,
                "conversion_rate": f.conversion_rate,
                "revenue": f.revenue,
                "avg_order_value": f.avg_order_value,
                "recommended_product_types": ["digital_guide", "course", "toolkit"],
            }
        )

    seg_rows = (
        await session.execute(
            select(UserSegment.segment_key, UnifiedUser.id)
            .select_from(UserSegment)
            .join(UnifiedUser, UnifiedUser.id == UserSegment.unified_user_id)
            .where(UserSegment.segment_key.in_(("high_ltv", "high_intent")))
            .limit(500)
        )
    ).all()
    if seg_rows:
        out.append(
            {
                "kind": "ltv_segment",
                "segment_keys": list({r[0] for r in seg_rows}),
                "sample_user_count": len(seg_rows),
                "recommended_product_types": ["premium_report", "subscription_content", "bundle"],
            }
        )

    logger.info("product_detection_scan", signals=len(out))
    return out


async def create_product_from_signal(
    session: AsyncSession,
    *,
    funnel_id: uuid.UUID | None,
    product_type: str,
    name: str,
    slug: str,
    niche_id: uuid.UUID | None,
) -> Product:
    signal: dict[str, Any] = {"origin": "detection_pipeline"}
    if funnel_id:
        f = await session.get(Funnel, funnel_id)
        if f:
            signal["funnel"] = {
                "id": str(f.id),
                "name": f.name,
                "conversion_rate": f.conversion_rate,
                "revenue": f.revenue,
            }

    p = Product(
        id=uuid.uuid4(),
        slug=slug,
        name=name,
        product_type=product_type,
        status="draft",
        niche_id=niche_id,
        source_funnel_id=funnel_id,
        source_signal=signal,
    )
    session.add(p)
    await session.flush()
    return p

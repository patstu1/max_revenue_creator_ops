"""Rollups and performance snapshots for products and bundles."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product_engine import Product, ProductMetric, Bundle


async def record_metric_snapshot(
    session: AsyncSession,
    *,
    product_id: uuid.UUID,
    period_start: date,
    period_end: date,
    conversions: int,
    revenue_cents: int,
    refunds_cents: int,
    views: int,
    engagement_score: float,
    meta: dict | None = None,
) -> ProductMetric:
    m = ProductMetric(
        id=uuid.uuid4(),
        product_id=product_id,
        period_start=period_start,
        period_end=period_end,
        conversions=conversions,
        revenue_cents=revenue_cents,
        refunds_cents=refunds_cents,
        views=views,
        engagement_score=engagement_score,
        meta=meta,
    )
    session.add(m)
    await session.flush()
    return m


async def get_product_performance(
    session: AsyncSession, product_id: uuid.UUID
) -> dict[str, Any]:
    rows = (
        await session.execute(
            select(ProductMetric)
            .where(ProductMetric.product_id == product_id)
            .order_by(ProductMetric.period_end.desc())
            .limit(90)
        )
    ).scalars().all()

    if not rows:
        return {"product_id": str(product_id), "metrics": [], "totals": {}}

    total_rev = sum(r.revenue_cents for r in rows)
    total_ref = sum(r.refunds_cents for r in rows)
    total_conv = sum(r.conversions for r in rows)
    total_views = sum(r.views for r in rows)

    return {
        "product_id": str(product_id),
        "metrics": [
            {
                "period_start": r.period_start.isoformat(),
                "period_end": r.period_end.isoformat(),
                "conversions": r.conversions,
                "revenue_cents": r.revenue_cents,
                "refunds_cents": r.refunds_cents,
                "views": r.views,
                "engagement_score": float(r.engagement_score or 0),
            }
            for r in rows
        ],
        "totals": {
            "revenue_cents": total_rev,
            "refunds_cents": total_ref,
            "conversions": total_conv,
            "views": total_views,
            "conversion_rate": total_conv / max(total_views, 1),
        },
    }


async def bundle_analytics(session: AsyncSession, bundle_id: uuid.UUID) -> dict[str, Any]:
    b = await session.get(Bundle, bundle_id)
    if not b:
        raise ValueError("bundle_not_found")
    return {"bundle_id": str(bundle_id), "analytics": b.analytics, "is_active": b.is_active}

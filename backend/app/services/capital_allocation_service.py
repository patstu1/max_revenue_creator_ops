"""Recommend scaling spend toward highest-ROI products (capital allocation).

For cross-segment strategic priors (niche × platform momentum, concentration), see
`revenue_scale_engine.compute_revenue_scale_intelligence` — product-level allocation here
weights recent `ProductMetric` revenue × engagement; combine with segment intel separately.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product_engine import CapitalAllocation, Product, ProductMetric

logger = structlog.get_logger()


async def run_allocation_pass(
    session: AsyncSession,
    *,
    period_month: str,
    total_budget_cents: int,
) -> list[CapitalAllocation]:
    """Allocate budget across products proportional to recent revenue & engagement."""
    products = (await session.execute(select(Product).where(Product.status == "published"))).scalars().all()
    scores: list[tuple[Any, float]] = []

    for p in products:
        m = (
            await session.execute(
                select(
                    func.coalesce(func.sum(ProductMetric.revenue_cents), 0),
                    func.coalesce(func.avg(ProductMetric.engagement_score), 0),
                ).where(ProductMetric.product_id == p.id)
            )
        ).one()
        rev, eng = float(m[0] or 0), float(m[1] or 0)
        score = rev * 0.7 + eng * 1000 * 0.3
        scores.append((p.id, score))

    total_score = sum(s for _, s in scores) or 1.0
    out: list[CapitalAllocation] = []

    for pid, sc in scores:
        share = sc / total_score
        rec = int(total_budget_cents * share)
        ca = CapitalAllocation(
            id=uuid.uuid4(),
            product_id=pid,
            period_month=period_month,
            recommended_spend_cents=rec,
            actual_spend_cents=0,
            expected_roi=Decimal("1.5") if sc > 0 else None,
            rationale={"score": sc, "share": share},
            status="proposed",
        )
        session.add(ca)
        out.append(ca)

    await session.flush()
    logger.info("capital_allocation_run", month=period_month, rows=len(out))
    return out

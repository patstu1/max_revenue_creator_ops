import uuid

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.avatar import Funnel

logger = structlog.get_logger()


async def create_funnel(
    session: AsyncSession,
    *,
    name: str,
    funnel_type: str,
    landing_url: str | None = None,
    offer_id: uuid.UUID | None = None,
    niche: str | None = None,
    config: dict | None = None,
) -> Funnel:
    funnel = Funnel(
        id=uuid.uuid4(),
        name=name,
        funnel_type=funnel_type,
        landing_url=landing_url,
        offer_id=offer_id,
        niche=niche,
        is_active=True,
        config=config or {},
    )
    session.add(funnel)
    await session.commit()
    await session.refresh(funnel)
    return funnel


async def list_funnels(
    session: AsyncSession,
    niche: str | None = None,
    funnel_type: str | None = None,
    active_only: bool = True,
) -> list[Funnel]:
    stmt = select(Funnel).order_by(desc(Funnel.created_at))
    if niche:
        stmt = stmt.where(Funnel.niche == niche)
    if funnel_type:
        stmt = stmt.where(Funnel.funnel_type == funnel_type)
    if active_only:
        stmt = stmt.where(Funnel.is_active == True)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def choose_funnel_type(
    session: AsyncSession,
    niche: str | None = None,
    offer_id: uuid.UUID | None = None,
) -> str:
    if offer_id:
        stmt = (
            select(Funnel)
            .where(Funnel.offer_id == offer_id, Funnel.is_active == True)
            .order_by(desc(Funnel.conversion_rate))
            .limit(1)
        )
        result = await session.execute(stmt)
        best = result.scalar_one_or_none()
        if best:
            return best.funnel_type

    if niche:
        stmt = (
            select(Funnel)
            .where(Funnel.niche == niche, Funnel.is_active == True)
            .order_by(desc(Funnel.conversion_rate))
            .limit(1)
        )
        result = await session.execute(stmt)
        best = result.scalar_one_or_none()
        if best:
            return best.funnel_type

    return "direct"


async def optimize_funnel_based_on_conversion(
    session: AsyncSession,
) -> list[dict]:
    stmt = (
        select(Funnel)
        .where(Funnel.is_active == True, Funnel.clicks > 0)
        .order_by(desc(Funnel.conversion_rate))
    )
    result = await session.execute(stmt)
    funnels = result.scalars().all()

    recommendations = []
    for funnel in funnels:
        if funnel.clicks >= 100 and funnel.conversion_rate < 0.01:
            recommendations.append({
                "funnel_id": str(funnel.id),
                "name": funnel.name,
                "action": "deactivate",
                "reason": f"Low conversion rate ({funnel.conversion_rate:.2%}) with {funnel.clicks} clicks",
            })
        elif funnel.clicks >= 50 and funnel.conversion_rate > 0.05:
            recommendations.append({
                "funnel_id": str(funnel.id),
                "name": funnel.name,
                "action": "scale",
                "reason": f"High conversion rate ({funnel.conversion_rate:.2%}) — recommend scaling",
            })

    return recommendations


async def record_funnel_event(
    session: AsyncSession,
    funnel_id: uuid.UUID,
    event_type: str,
    revenue: float = 0,
) -> Funnel:
    stmt = select(Funnel).where(Funnel.id == funnel_id)
    result = await session.execute(stmt)
    funnel = result.scalar_one_or_none()
    if funnel is None:
        raise ValueError("Funnel not found")

    if event_type == "click":
        funnel.clicks += 1
    elif event_type == "conversion":
        funnel.conversions += 1
        funnel.revenue += revenue

    if funnel.clicks > 0:
        funnel.conversion_rate = funnel.conversions / funnel.clicks

    await session.commit()
    await session.refresh(funnel)
    return funnel


async def get_funnel_summary(session: AsyncSession) -> dict:
    total = (await session.execute(select(func.count(Funnel.id)))).scalar() or 0
    active = (await session.execute(select(func.count(Funnel.id)).where(Funnel.is_active == True))).scalar() or 0
    total_clicks = (await session.execute(select(func.sum(Funnel.clicks)))).scalar() or 0
    total_conversions = (await session.execute(select(func.sum(Funnel.conversions)))).scalar() or 0
    total_revenue = (await session.execute(select(func.sum(Funnel.revenue)))).scalar() or 0

    return {
        "total_funnels": total,
        "active_funnels": active,
        "total_clicks": total_clicks,
        "total_conversions": total_conversions,
        "total_revenue": float(total_revenue),
    }

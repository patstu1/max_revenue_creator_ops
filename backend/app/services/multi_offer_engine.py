import uuid
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.batch_generation import LandingPageOffer
from app.models.landing_page import LandingPage
from app.models.offer import Offer
from app.services.offer_rotation_engine import compute_offer_epc_rankings

logger = structlog.get_logger()


async def assign_offers_to_landing_page(
    session: AsyncSession,
    landing_page_id: uuid.UUID,
    offer_ids: list[uuid.UUID],
) -> list[LandingPageOffer]:
    existing_stmt = select(LandingPageOffer).where(
        LandingPageOffer.landing_page_id == landing_page_id
    )
    existing = (await session.execute(existing_stmt)).scalars().all()
    existing_offer_ids = {str(e.offer_id) for e in existing}

    assignments = []
    position = len(existing)
    for offer_id in offer_ids:
        if str(offer_id) in existing_offer_ids:
            continue

        offer = (
            await session.execute(select(Offer).where(Offer.id == offer_id))
        ).scalar_one_or_none()
        if offer is None:
            continue

        lpo = LandingPageOffer(
            id=uuid.uuid4(),
            landing_page_id=landing_page_id,
            offer_id=offer_id,
            position=position,
            headline=offer.name,
            description=offer.description,
            cta_text=f"Get {offer.name}",
            cta_url=offer.url if hasattr(offer, "url") else None,
            is_active=True,
        )
        session.add(lpo)
        assignments.append(lpo)
        position += 1

    if assignments:
        await session.commit()
        for a in assignments:
            await session.refresh(a)

    return assignments


async def auto_assign_best_offers(
    session: AsyncSession,
    landing_page_id: uuid.UUID,
    niche_id: uuid.UUID | None = None,
    max_offers: int = 3,
) -> list[LandingPageOffer]:
    page = (
        await session.execute(
            select(LandingPage).where(LandingPage.id == landing_page_id)
        )
    ).scalar_one_or_none()
    if page is None:
        raise ValueError("Landing page not found")

    effective_niche = niche_id
    if effective_niche is None and page.offer_id:
        offer = (
            await session.execute(select(Offer).where(Offer.id == page.offer_id))
        ).scalar_one_or_none()
        if offer and hasattr(offer, "niche_id"):
            effective_niche = offer.niche_id

    rankings = await compute_offer_epc_rankings(
        session, niche_id=effective_niche, lookback_days=14
    )

    top_offer_ids = [r["offer_id"] for r in rankings[:max_offers]]

    if not top_offer_ids:
        fallback_stmt = (
            select(Offer)
            .where(Offer.is_active == True)
            .order_by(desc(Offer.created_at))
            .limit(max_offers)
        )
        if effective_niche:
            fallback_stmt = fallback_stmt.where(Offer.niche_id == effective_niche)
        fallback_offers = (await session.execute(fallback_stmt)).scalars().all()
        top_offer_ids = [o.id for o in fallback_offers]

    return await assign_offers_to_landing_page(session, landing_page_id, top_offer_ids)


async def rerank_landing_page_offers(
    session: AsyncSession,
    landing_page_id: uuid.UUID,
) -> list[LandingPageOffer]:
    stmt = (
        select(LandingPageOffer)
        .where(LandingPageOffer.landing_page_id == landing_page_id)
        .where(LandingPageOffer.is_active == True)
    )
    result = await session.execute(stmt)
    offers = list(result.scalars().all())

    if len(offers) <= 1:
        return offers

    for lpo in offers:
        if lpo.clicks > 0:
            lpo_epc = lpo.revenue / lpo.clicks
        else:
            lpo_epc = 0
        lpo._sort_epc = lpo_epc

    offers.sort(key=lambda x: x._sort_epc, reverse=True)

    for i, lpo in enumerate(offers):
        lpo.position = i
        del lpo._sort_epc

    await session.commit()
    for lpo in offers:
        await session.refresh(lpo)

    logger.info(
        "landing_page_offers_reranked",
        landing_page_id=str(landing_page_id),
        count=len(offers),
    )
    return offers


async def get_landing_page_offers(
    session: AsyncSession,
    landing_page_id: uuid.UUID,
) -> list[LandingPageOffer]:
    stmt = (
        select(LandingPageOffer)
        .where(LandingPageOffer.landing_page_id == landing_page_id)
        .where(LandingPageOffer.is_active == True)
        .order_by(LandingPageOffer.position)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def record_offer_click(
    session: AsyncSession,
    landing_page_offer_id: uuid.UUID,
) -> LandingPageOffer | None:
    stmt = select(LandingPageOffer).where(LandingPageOffer.id == landing_page_offer_id)
    result = await session.execute(stmt)
    lpo = result.scalar_one_or_none()
    if lpo is None:
        return None

    lpo.clicks = (lpo.clicks or 0) + 1
    await session.commit()
    await session.refresh(lpo)
    return lpo


async def record_offer_impression(
    session: AsyncSession,
    landing_page_offer_id: uuid.UUID,
) -> LandingPageOffer | None:
    stmt = select(LandingPageOffer).where(LandingPageOffer.id == landing_page_offer_id)
    result = await session.execute(stmt)
    lpo = result.scalar_one_or_none()
    if lpo is None:
        return None

    lpo.impressions = (lpo.impressions or 0) + 1
    await session.commit()
    await session.refresh(lpo)
    return lpo


async def get_multi_offer_summary(session: AsyncSession) -> dict:
    total_pages = (
        await session.execute(
            select(func.count(func.distinct(LandingPageOffer.landing_page_id)))
        )
    ).scalar() or 0
    total_assignments = (
        await session.execute(select(func.count(LandingPageOffer.id)))
    ).scalar() or 0
    total_clicks = (
        await session.execute(
            select(func.coalesce(func.sum(LandingPageOffer.clicks), 0))
        )
    ).scalar() or 0
    total_revenue = (
        await session.execute(
            select(func.coalesce(func.sum(LandingPageOffer.revenue), 0))
        )
    ).scalar() or 0

    return {
        "pages_with_multi_offer": total_pages,
        "total_offer_assignments": total_assignments,
        "total_clicks": int(total_clicks),
        "total_revenue": float(total_revenue),
    }

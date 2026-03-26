import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.schemas.batch_generation import (
    LandingPageOfferCreate,
    LandingPageOfferResponse,
    MultiOfferSummary,
)
from app.services import audit_service, multi_offer_engine

router = APIRouter(prefix="/multi-offer", tags=["multi-offer"])


@router.post("/assign", response_model=list[LandingPageOfferResponse], status_code=201)
async def assign_offers(
    body: LandingPageOfferCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    assignments = await multi_offer_engine.assign_offers_to_landing_page(
        session,
        landing_page_id=body.landing_page_id,
        offer_ids=body.offer_ids,
    )
    await audit_service.write_audit_log(
        session,
        action="assign_multi_offers",
        resource_type="landing_page",
        resource_id=str(body.landing_page_id),
        user_id=current_user.id,
        details={"offer_count": len(assignments)},
    )
    return assignments


@router.post("/auto-assign/{landing_page_id}", response_model=list[LandingPageOfferResponse])
async def auto_assign_best(
    landing_page_id: uuid.UUID,
    niche_id: uuid.UUID | None = Query(None),
    max_offers: int = Query(3, ge=1, le=10),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    try:
        assignments = await multi_offer_engine.auto_assign_best_offers(
            session,
            landing_page_id=landing_page_id,
            niche_id=niche_id,
            max_offers=max_offers,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await audit_service.write_audit_log(
        session,
        action="auto_assign_multi_offers",
        resource_type="landing_page",
        resource_id=str(landing_page_id),
        user_id=current_user.id,
        details={"offers_assigned": len(assignments)},
    )
    return assignments


@router.post("/rerank/{landing_page_id}", response_model=list[LandingPageOfferResponse])
async def rerank_offers(
    landing_page_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    offers = await multi_offer_engine.rerank_landing_page_offers(
        session, landing_page_id
    )
    return offers


@router.get("/page/{landing_page_id}", response_model=list[LandingPageOfferResponse])
async def get_page_offers(
    landing_page_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return await multi_offer_engine.get_landing_page_offers(session, landing_page_id)


@router.post("/click/{landing_page_offer_id}")
async def record_click(
    landing_page_offer_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
):
    lpo = await multi_offer_engine.record_offer_click(session, landing_page_offer_id)
    if lpo is None:
        raise HTTPException(status_code=404, detail="Landing page offer not found")
    return {"clicks": lpo.clicks}


@router.post("/impression/{landing_page_offer_id}")
async def record_impression(
    landing_page_offer_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
):
    lpo = await multi_offer_engine.record_offer_impression(session, landing_page_offer_id)
    if lpo is None:
        raise HTTPException(status_code=404, detail="Landing page offer not found")
    return {"impressions": lpo.impressions}


@router.get("/summary", response_model=MultiOfferSummary)
async def get_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    data = await multi_offer_engine.get_multi_offer_summary(session)
    return MultiOfferSummary(**data)

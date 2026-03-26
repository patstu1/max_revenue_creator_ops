import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import audit_service, ltv_engine

router = APIRouter(prefix="/ltv", tags=["ltv-offers"])


@router.get("/tiers")
async def list_tiers(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await ltv_engine.list_offer_tiers(session)


@router.post("/tiers/seed")
async def seed_tiers(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    created = await ltv_engine.seed_offer_tiers(session)
    return {"tiers_created": created}


@router.post("/classify")
async def classify_offer(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    tier = await ltv_engine.classify_offer_tier(
        session, payout=data.get("payout", 0), is_recurring=data.get("is_recurring", False),
    )
    if not tier:
        return {"tier": None}
    return {"tier_name": tier.tier_name, "tier_level": tier.tier_level, "strategy": tier.strategy_notes}


@router.get("/high-ticket")
async def list_high_ticket(
    niche: Optional[str] = Query(None),
    min_ltv: float = Query(0, ge=0),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await ltv_engine.list_high_ticket_offers(session, niche=niche, min_ltv=min_ltv)


@router.post("/high-ticket", status_code=201)
async def create_high_ticket(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    offer = await ltv_engine.create_high_ticket_offer(session, **data)
    await audit_service.write_audit_log(
        session, action="create_high_ticket_offer", resource_type="high_ticket_offer",
        resource_id=str(offer.id), user_id=current_user.id,
        details={"payout": offer.payout_amount, "ltv": offer.estimated_ltv},
    )
    return offer


@router.get("/chains")
async def list_chains(
    niche: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await ltv_engine.list_offer_chains(session, niche=niche)


@router.post("/chains", status_code=201)
async def create_chain(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    chain = await ltv_engine.create_offer_chain(session, **data)
    await audit_service.write_audit_log(
        session, action="create_offer_chain", resource_type="backend_offer_chain",
        resource_id=str(chain.id), user_id=current_user.id,
        details={"chain_value": chain.total_chain_value},
    )
    return chain


@router.get("/chains/best/{niche}")
async def best_chain(
    niche: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    chain = await ltv_engine.best_chain_for_niche(session, niche)
    if not chain:
        return {"chain": None, "niche": niche}
    return chain


@router.post("/subscriptions/event")
async def record_sub_event(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    tracker = await ltv_engine.record_subscription_event(
        session,
        offer_id=uuid.UUID(data["offer_id"]),
        subscriber_ref=data["subscriber_ref"],
        event_type=data["event_type"],
        amount=data.get("amount", 0),
        **{k: v for k, v in data.items() if k not in ("offer_id", "subscriber_ref", "event_type", "amount")},
    )
    return tracker


@router.get("/cohorts")
async def ltv_cohorts(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "analyst")),
):
    return await ltv_engine.compute_ltv_cohorts(session)


@router.get("/forecast")
async def revenue_forecast(
    months: int = Query(6, ge=1, le=24),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "analyst")),
):
    return await ltv_engine.forecast_revenue(session, months_ahead=months)


@router.get("/summary")
async def ltv_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await ltv_engine.get_ltv_summary(session)

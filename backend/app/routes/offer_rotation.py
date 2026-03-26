import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.schemas.offer_rotation import (
    OfferEPCRanking,
    OfferPerformanceSnapshotListResponse,
    OfferPerformanceSnapshotResponse,
    OfferRotationRuleCreate,
    OfferRotationRuleListResponse,
    OfferRotationRuleResponse,
    OfferRotationRuleUpdate,
)
from app.services import audit_service, offer_rotation_engine

router = APIRouter(prefix="/offer-rotation", tags=["offer-rotation"])


@router.post("/rules", response_model=OfferRotationRuleResponse, status_code=201)
async def create_rotation_rule(
    body: OfferRotationRuleCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    rule = await offer_rotation_engine.create_rotation_rule(
        session,
        niche_id=body.niche_id,
        platform_id=body.platform_id,
        strategy=body.strategy.value,
        min_impressions_before_rotate=body.min_impressions_before_rotate,
        fatigue_threshold_pct=body.fatigue_threshold_pct,
        fatigue_window_days=body.fatigue_window_days,
        is_active=body.is_active,
        config=body.config,
    )
    await audit_service.write_audit_log(
        session,
        action="create_rotation_rule",
        resource_type="offer_rotation_rule",
        resource_id=str(rule.id),
        user_id=current_user.id,
        details={"strategy": body.strategy.value},
    )
    return rule


@router.get("/rules", response_model=OfferRotationRuleListResponse)
async def list_rotation_rules(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await offer_rotation_engine.list_rotation_rules(
        session, page=page, per_page=per_page
    )
    return OfferRotationRuleListResponse(
        items=items, total=total, page=page, per_page=per_page
    )


@router.get("/rules/{rule_id}", response_model=OfferRotationRuleResponse)
async def get_rotation_rule(
    rule_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    rule = await offer_rotation_engine.get_rotation_rule(session, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rotation rule not found")
    return rule


@router.put("/rules/{rule_id}", response_model=OfferRotationRuleResponse)
async def update_rotation_rule(
    rule_id: uuid.UUID,
    body: OfferRotationRuleUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    updates = body.model_dump(exclude_none=True)
    if "strategy" in updates:
        updates["strategy"] = updates["strategy"].value if hasattr(updates["strategy"], "value") else updates["strategy"]

    rule = await offer_rotation_engine.update_rotation_rule(session, rule_id, **updates)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rotation rule not found")

    await audit_service.write_audit_log(
        session,
        action="update_rotation_rule",
        resource_type="offer_rotation_rule",
        resource_id=str(rule_id),
        user_id=current_user.id,
        details=updates,
    )
    return rule


@router.get("/rankings", response_model=list[OfferEPCRanking])
async def get_epc_rankings(
    niche_id: uuid.UUID | None = Query(None),
    platform_id: uuid.UUID | None = Query(None),
    lookback_days: int = Query(30, ge=1, le=365),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    rankings = await offer_rotation_engine.compute_offer_epc_rankings(
        session,
        niche_id=niche_id,
        platform_id=platform_id,
        lookback_days=lookback_days,
    )
    return rankings


@router.post("/run-cycle")
async def run_rotation_cycle(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    results = await offer_rotation_engine.run_offer_rotation_cycle(session)
    await audit_service.write_audit_log(
        session,
        action="run_offer_rotation_cycle",
        resource_type="offer_rotation",
        user_id=current_user.id,
        details={"rules_processed": len(results)},
    )
    return {"rules_processed": len(results), "results": results}


@router.get("/best-offer/{niche_id}")
async def get_best_offer(
    niche_id: uuid.UUID,
    strategy: str = Query("highest_epc"),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    result = await offer_rotation_engine.get_best_offer_for_niche(
        session, niche_id=niche_id, strategy=strategy
    )
    if result is None:
        raise HTTPException(status_code=404, detail="No offers found for this niche")
    return result


@router.get(
    "/snapshots",
    response_model=OfferPerformanceSnapshotListResponse,
)
async def list_snapshots(
    rule_id: uuid.UUID | None = Query(None),
    offer_id: uuid.UUID | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await offer_rotation_engine.list_performance_snapshots(
        session, rule_id=rule_id, offer_id=offer_id, page=page, per_page=per_page
    )
    return OfferPerformanceSnapshotListResponse(
        items=items, total=total, page=page, per_page=per_page
    )

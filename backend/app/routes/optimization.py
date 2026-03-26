import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.enums import (
    OptimizationRecommendationStatus,
    OptimizationRecommendationType,
    OptimizationRunType,
)
from app.models.user import User
from app.schemas.optimization import (
    OptimizationRecommendationListResponse,
    OptimizationRecommendationResponse,
    OptimizationRecommendationUpdate,
    OptimizationRunListResponse,
    OptimizationRunResponse,
)
from app.services import audit_service, optimization_engine

router = APIRouter(prefix="/optimization", tags=["optimization"])


@router.post("/runs", response_model=OptimizationRunResponse, status_code=201)
async def trigger_optimization_run(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    run = await optimization_engine.run_nightly_optimization(
        session, run_type=OptimizationRunType.MANUAL.value
    )
    await audit_service.write_audit_log(
        session,
        action="trigger_optimization_run",
        resource_type="optimization_run",
        resource_id=str(run.id),
        user_id=current_user.id,
        details={"run_type": run.run_type, "recommendations": run.recommendations_count},
    )
    return OptimizationRunResponse(
        id=run.id,
        run_type=run.run_type,
        status=run.status,
        started_at=run.started_at,
        completed_at=run.completed_at,
        metrics=run.metrics,
        recommendations_count=run.recommendations_count,
        created_at=run.created_at,
    )


@router.get("/runs", response_model=OptimizationRunListResponse)
async def list_optimization_runs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await optimization_engine.get_optimization_runs(session, page, per_page)
    return OptimizationRunListResponse(
        items=[
            OptimizationRunResponse(
                id=r.id,
                run_type=r.run_type,
                status=r.status,
                started_at=r.started_at,
                completed_at=r.completed_at,
                metrics=r.metrics,
                recommendations_count=r.recommendations_count,
                created_at=r.created_at,
            )
            for r in items
        ],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/runs/{run_id}", response_model=OptimizationRunResponse)
async def get_optimization_run(
    run_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    run = await optimization_engine.get_optimization_run_by_id(session, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Optimization run not found")
    return OptimizationRunResponse(
        id=run.id,
        run_type=run.run_type,
        status=run.status,
        started_at=run.started_at,
        completed_at=run.completed_at,
        metrics=run.metrics,
        recommendations_count=run.recommendations_count,
        created_at=run.created_at,
    )


@router.get("/recommendations", response_model=OptimizationRecommendationListResponse)
async def list_recommendations(
    run_id: uuid.UUID | None = Query(None),
    recommendation_type: str | None = Query(None),
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await optimization_engine.get_recommendations(
        session,
        run_id=run_id,
        recommendation_type=recommendation_type,
        status=status,
        page=page,
        per_page=per_page,
    )
    return OptimizationRecommendationListResponse(
        items=[
            OptimizationRecommendationResponse(
                id=rec.id,
                run_id=rec.run_id,
                recommendation_type=rec.recommendation_type,
                entity_type=rec.entity_type,
                entity_id=rec.entity_id,
                title=rec.title,
                description=rec.description,
                priority=rec.priority,
                score=rec.score,
                action_data=rec.action_data,
                status=rec.status,
                resolved_at=rec.resolved_at,
                resolved_by_id=rec.resolved_by_id,
                created_at=rec.created_at,
                updated_at=rec.updated_at,
            )
            for rec in items
        ],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.put(
    "/recommendations/{recommendation_id}",
    response_model=OptimizationRecommendationResponse,
)
async def update_recommendation(
    recommendation_id: uuid.UUID,
    body: OptimizationRecommendationUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    if body.status is None:
        raise HTTPException(status_code=400, detail="Status is required")

    rec = await optimization_engine.update_recommendation_status(
        session,
        recommendation_id=recommendation_id,
        status=body.status.value,
        resolved_by_id=current_user.id,
    )
    if rec is None:
        raise HTTPException(status_code=404, detail="Recommendation not found")

    await audit_service.write_audit_log(
        session,
        action="update_recommendation",
        resource_type="optimization_recommendation",
        resource_id=str(recommendation_id),
        user_id=current_user.id,
        details={"status": body.status.value},
    )

    return OptimizationRecommendationResponse(
        id=rec.id,
        run_id=rec.run_id,
        recommendation_type=rec.recommendation_type,
        entity_type=rec.entity_type,
        entity_id=rec.entity_id,
        title=rec.title,
        description=rec.description,
        priority=rec.priority,
        score=rec.score,
        action_data=rec.action_data,
        status=rec.status,
        resolved_at=rec.resolved_at,
        resolved_by_id=rec.resolved_by_id,
        created_at=rec.created_at,
        updated_at=rec.updated_at,
    )


@router.post(
    "/recommendations/{recommendation_id}/implement",
)
async def implement_recommendation(
    recommendation_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    try:
        result = await optimization_engine.implement_clone_winner(
            session,
            recommendation_id=recommendation_id,
            current_user_id=current_user.id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await audit_service.write_audit_log(
        session,
        action="implement_recommendation",
        resource_type="optimization_recommendation",
        resource_id=str(recommendation_id),
        user_id=current_user.id,
        details=result,
    )
    return result


@router.get("/rankings")
async def get_rankings(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return await optimization_engine.get_latest_rankings(session)


@router.get("/summary")
async def get_optimization_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    runs, total_runs = await optimization_engine.get_optimization_runs(session, page=1, per_page=1)
    latest_run = runs[0] if runs else None

    pending_recs, pending_total = await optimization_engine.get_recommendations(
        session, status=OptimizationRecommendationStatus.PENDING.value, page=1, per_page=1
    )

    rankings = await optimization_engine.get_latest_rankings(session)

    return {
        "total_runs": total_runs,
        "latest_run": {
            "id": str(latest_run.id),
            "run_type": latest_run.run_type,
            "status": latest_run.status,
            "started_at": latest_run.started_at.isoformat(),
            "completed_at": latest_run.completed_at.isoformat() if latest_run.completed_at else None,
            "recommendations_count": latest_run.recommendations_count,
        } if latest_run else None,
        "pending_recommendations": pending_total,
        "top_hooks": (rankings.get("rankings", {}).get("hooks", []))[:5],
        "top_niches": (rankings.get("rankings", {}).get("niches", []))[:5],
        "top_accounts": (rankings.get("rankings", {}).get("accounts", []))[:5],
    }

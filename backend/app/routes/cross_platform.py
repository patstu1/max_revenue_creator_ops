import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import audit_service, cross_platform_engine

router = APIRouter(prefix="/cross-platform", tags=["cross-platform"])


@router.get("/winners")
async def list_winners(
    min_views: int = Query(5000, ge=0),
    min_engagement_rate: float = Query(0.05, ge=0),
    lookback_days: int = Query(14, ge=1, le=90),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await cross_platform_engine.find_winners(
        session, min_views=min_views, min_engagement_rate=min_engagement_rate,
        lookback_days=lookback_days, limit=limit,
    )


@router.post("/replicate/{variant_id}")
async def replicate_winner(
    variant_id: uuid.UUID,
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    target_platforms = data.get("target_platforms", [])
    if not target_platforms:
        from fastapi import HTTPException
        raise HTTPException(400, "target_platforms is required")

    created = await cross_platform_engine.replicate_winner(session, variant_id, target_platforms)

    await audit_service.write_audit_log(
        session, action="replicate_winner", resource_type="content_variant",
        resource_id=str(variant_id), user_id=current_user.id,
        details={"targets": target_platforms, "created": len(created)},
    )
    return {"original_variant_id": str(variant_id), "replicated": created}


@router.get("/scaling-recommendations")
async def scaling_recommendations(
    lookback_days: int = Query(14, ge=1, le=90),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await cross_platform_engine.compute_scaling_recommendations(session, lookback_days)


@router.get("/summary")
async def cross_platform_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await cross_platform_engine.get_cross_platform_summary(session)

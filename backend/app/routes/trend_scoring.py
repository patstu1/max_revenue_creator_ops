from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import trend_score_engine
from app.services.trend_source_adapters import list_available_adapters

router = APIRouter(prefix="/trend-scoring", tags=["trend-scoring"])


@router.get("/ranked")
async def ranked_trends(
    limit: int = Query(50, ge=1, le=200),
    niche: Optional[str] = Query(None),
    platform: Optional[str] = Query(None),
    min_score: float = Query(0.0, ge=0, le=1),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await trend_score_engine.score_and_rank_trends(
        session, limit=limit, niche=niche, platform=platform, min_score=min_score,
    )


@router.get("/adapters")
async def available_adapters(
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return {"adapters": list_available_adapters()}

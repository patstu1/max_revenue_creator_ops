from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services.feature_flags import apply_max_revenue_profile
from app.services.revenue_command_service import get_revenue_overview
from app.services.revenue_scale_engine import compute_revenue_scale_intelligence

router = APIRouter(prefix="/revenue", tags=["revenue"])


@router.get("/overview")
async def revenue_overview(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    return await get_revenue_overview(session)


@router.get("/scale-intelligence")
async def revenue_scale_intelligence(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    """
    Advanced multi-factor revenue scaling: segment ranks, composite scores (S/A/B/C),
    trend & revenue velocity, readiness, saturation, portfolio HHI, hypothetical budget split.
    """
    return await compute_revenue_scale_intelligence(session)


@router.post("/apply-max-profile")
async def revenue_apply_max_profile(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin")),
):
    n = await apply_max_revenue_profile(session)
    await session.commit()
    return {"ok": True, "flags_enabled": n}

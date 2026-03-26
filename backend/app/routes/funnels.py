import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import audit_service, funnel_service

router = APIRouter(prefix="/funnels", tags=["funnels"])


@router.get("")
async def list_funnels(
    niche: Optional[str] = Query(None),
    funnel_type: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    funnels = await funnel_service.list_funnels(session, niche, funnel_type)
    return [
        {
            "id": str(f.id), "name": f.name, "funnel_type": f.funnel_type,
            "landing_url": f.landing_url, "niche": f.niche,
            "conversion_rate": f.conversion_rate, "clicks": f.clicks,
            "conversions": f.conversions, "revenue": f.revenue,
            "is_active": f.is_active,
        }
        for f in funnels
    ]


@router.post("", status_code=201)
async def create_funnel(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    funnel = await funnel_service.create_funnel(
        session,
        name=data["name"],
        funnel_type=data["funnel_type"],
        landing_url=data.get("landing_url"),
        offer_id=data.get("offer_id"),
        niche=data.get("niche"),
        config=data.get("config", {}),
    )
    await audit_service.write_audit_log(
        session, action="create_funnel", resource_type="funnel",
        resource_id=str(funnel.id), user_id=current_user.id,
        details={"name": funnel.name, "type": funnel.funnel_type},
    )
    return {"id": str(funnel.id), "name": funnel.name, "funnel_type": funnel.funnel_type}


@router.post("/{funnel_id}/event")
async def record_event(
    funnel_id: uuid.UUID,
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    funnel = await funnel_service.record_funnel_event(
        session, funnel_id,
        event_type=data["event_type"],
        revenue=data.get("revenue", 0),
    )
    return {"id": str(funnel.id), "clicks": funnel.clicks, "conversions": funnel.conversions, "revenue": funnel.revenue}


@router.get("/choose")
async def choose_funnel(
    niche: Optional[str] = Query(None),
    offer_id: Optional[uuid.UUID] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    funnel_type = await funnel_service.choose_funnel_type(session, niche, offer_id)
    return {"recommended_funnel_type": funnel_type}


@router.get("/optimize")
async def optimize_funnels(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    return await funnel_service.optimize_funnel_based_on_conversion(session)


@router.get("/summary")
async def funnel_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await funnel_service.get_funnel_summary(session)

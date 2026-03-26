from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.attribution import (
    AttributionDashboardResponse,
    ConversionEventCreate,
    ConversionEventResponse,
    RevenueEventCreate,
    RevenueEventResponse,
)
from app.services.attribution import attribution_dashboard, create_conversion_event, create_revenue_event
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/attribution", tags=["attribution"])


@router.post("/conversions", response_model=ConversionEventResponse, status_code=201)
async def post_conversion_event(
    body: ConversionEventCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        event = await create_conversion_event(session, body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    await write_audit_log(
        session=session,
        action="conversion_event_create",
        resource_type="conversion_event",
        resource_id=str(event.id),
        user_id=current_user.id,
        details={"offer_id": str(event.offer_id), "affiliate_link_id": str(event.affiliate_link_id)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return ConversionEventResponse.model_validate(event)


@router.post("/revenue", response_model=RevenueEventResponse, status_code=201)
async def post_revenue_event(
    body: RevenueEventCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        event = await create_revenue_event(session, body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    await write_audit_log(
        session=session,
        action="revenue_event_create",
        resource_type="revenue_event",
        resource_id=str(event.id),
        user_id=current_user.id,
        details={"offer_id": str(event.offer_id), "amount": float(event.amount)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return RevenueEventResponse.model_validate(event)


@router.get("/dashboard", response_model=AttributionDashboardResponse)
async def get_attribution_dashboard(
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    end = end_date or datetime.now(timezone.utc)
    start = start_date or (end - timedelta(days=29))
    if end < start:
        raise HTTPException(status_code=400, detail="end_date must be >= start_date")
    payload = await attribution_dashboard(session, start, end)
    return AttributionDashboardResponse(**payload)

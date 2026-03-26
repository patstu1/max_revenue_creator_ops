import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.schemas.tracking_pixel import (
    LandingPagePixelAssign,
    LandingPagePixelResponse,
    PixelSummary,
    TrackingPixelCreate,
    TrackingPixelListResponse,
    TrackingPixelResponse,
    TrackingPixelUpdate,
)
from app.services import audit_service, pixel_manager

router = APIRouter(prefix="/tracking-pixels", tags=["tracking-pixels"])


@router.post("", response_model=TrackingPixelResponse, status_code=201)
async def create_pixel(
    body: TrackingPixelCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    pixel = await pixel_manager.create_pixel(
        session,
        name=body.name,
        provider=body.provider.value,
        pixel_id=body.pixel_id,
        access_token=body.access_token,
        inject_on_all_pages=body.inject_on_all_pages,
        niche_ids=body.niche_ids,
        event_config=body.event_config,
        config=body.config,
    )
    await audit_service.write_audit_log(
        session,
        action="create_tracking_pixel",
        resource_type="tracking_pixel",
        resource_id=str(pixel.id),
        user_id=current_user.id,
        details={"name": body.name, "provider": body.provider.value},
    )
    return pixel


@router.get("", response_model=TrackingPixelListResponse)
async def list_pixels(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await pixel_manager.list_pixels(session, page=page, per_page=per_page)
    return TrackingPixelListResponse(items=items, total=total, page=page, per_page=per_page)


@router.put("/{pixel_uuid}", response_model=TrackingPixelResponse)
async def update_pixel(
    pixel_uuid: uuid.UUID,
    body: TrackingPixelUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    updates = body.model_dump(exclude_none=True)
    pixel = await pixel_manager.update_pixel(session, pixel_uuid, **updates)
    if pixel is None:
        raise HTTPException(status_code=404, detail="Tracking pixel not found")

    await audit_service.write_audit_log(
        session,
        action="update_tracking_pixel",
        resource_type="tracking_pixel",
        resource_id=str(pixel_uuid),
        user_id=current_user.id,
        details=updates,
    )
    return pixel


@router.post("/assign", response_model=LandingPagePixelResponse, status_code=201)
async def assign_to_landing_page(
    body: LandingPagePixelAssign,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    try:
        assignment = await pixel_manager.assign_pixel_to_landing_page(
            session,
            landing_page_id=body.landing_page_id,
            pixel_uuid=body.pixel_id,
            events=body.events,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return assignment


@router.post("/auto-assign/{landing_page_id}")
async def auto_assign_pixels(
    landing_page_id: uuid.UUID,
    niche_id: uuid.UUID | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    assignments = await pixel_manager.auto_assign_pixels_to_page(
        session, landing_page_id, niche_id=niche_id
    )
    return {"assigned": len(assignments)}


@router.get("/html/{landing_page_id}")
async def get_pixel_html(
    landing_page_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    html = await pixel_manager.get_pixel_html_for_landing_page(session, landing_page_id)
    return {"html": html}


@router.get("/summary", response_model=PixelSummary)
async def get_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    data = await pixel_manager.get_pixel_summary(session)
    return PixelSummary(**data)

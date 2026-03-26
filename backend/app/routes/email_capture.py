import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.schemas.subscriber import (
    DripSequenceCreate,
    DripSequenceListResponse,
    DripSequenceResponse,
    EmailCaptureSummary,
    SubscriberCapture,
    SubscriberListResponse,
    SubscriberResponse,
)
from app.services import audit_service, email_capture_engine

router = APIRouter(prefix="/email-capture", tags=["email-capture"])


@router.post("/subscribe", response_model=SubscriberResponse, status_code=201)
async def capture_subscriber(
    body: SubscriberCapture,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")

    subscriber, is_new = await email_capture_engine.capture_subscriber(
        session,
        email=body.email,
        phone=body.phone,
        first_name=body.first_name,
        last_name=body.last_name,
        source=body.source,
        source_landing_page_id=body.source_landing_page_id,
        source_post_id=body.source_post_id,
        niche_id=body.niche_id,
        tags=body.tags,
        ip_address=ip,
        user_agent=ua,
    )
    return subscriber


@router.post("/unsubscribe")
async def unsubscribe(
    email: str,
    session: AsyncSession = Depends(get_db),
):
    result = await email_capture_engine.unsubscribe(session, email)
    if not result:
        raise HTTPException(status_code=404, detail="Subscriber not found")
    return {"status": "unsubscribed", "email": email}


@router.get("/subscribers", response_model=SubscriberListResponse)
async def list_subscribers(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    status: str | None = Query(None),
    niche_id: uuid.UUID | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await email_capture_engine.list_subscribers(
        session, page=page, per_page=per_page, status=status, niche_id=niche_id
    )
    return SubscriberListResponse(items=items, total=total, page=page, per_page=per_page)


@router.post("/drip-sequences", response_model=DripSequenceResponse, status_code=201)
async def create_drip_sequence(
    body: DripSequenceCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    seq = await email_capture_engine.create_drip_sequence(
        session,
        name=body.name,
        description=body.description,
        niche_id=body.niche_id,
        trigger_on_opt_in=body.trigger_on_opt_in,
        steps_data=[s.model_dump() for s in body.steps],
        config=body.config,
        created_by_id=current_user.id,
    )
    await audit_service.write_audit_log(
        session,
        action="create_drip_sequence",
        resource_type="drip_sequence",
        resource_id=str(seq.id),
        user_id=current_user.id,
        details={"name": body.name, "steps": len(body.steps)},
    )
    return seq


@router.get("/drip-sequences", response_model=DripSequenceListResponse)
async def list_drip_sequences(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await email_capture_engine.list_drip_sequences(
        session, page=page, per_page=per_page
    )
    return DripSequenceListResponse(items=items, total=total, page=page, per_page=per_page)


@router.post("/drip-sequences/{sequence_id}/activate", response_model=DripSequenceResponse)
async def activate_sequence(
    sequence_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    try:
        seq = await email_capture_engine.activate_drip_sequence(session, sequence_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await audit_service.write_audit_log(
        session,
        action="activate_drip_sequence",
        resource_type="drip_sequence",
        resource_id=str(sequence_id),
        user_id=current_user.id,
    )
    return seq


@router.post("/drip-sequences/{sequence_id}/pause", response_model=DripSequenceResponse)
async def pause_sequence(
    sequence_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    try:
        seq = await email_capture_engine.pause_drip_sequence(session, sequence_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return seq


@router.post("/process-drips")
async def process_drip_sends(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    results = await email_capture_engine.process_drip_sends(session)
    return {"processed": len(results), "results": results}


@router.get("/summary", response_model=EmailCaptureSummary)
async def get_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    data = await email_capture_engine.get_email_capture_summary(session)
    return EmailCaptureSummary(**data)

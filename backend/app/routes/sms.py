import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import audit_service, sms_engine

router = APIRouter(prefix="/sms", tags=["sms"])


@router.get("/subscribers")
async def list_subscribers(
    niche: Optional[str] = Query(None),
    active_only: bool = Query(True),
    limit: int = Query(100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return await sms_engine.list_subscribers(session, niche=niche, active_only=active_only, limit=limit)


@router.post("/subscribers", status_code=201)
async def add_subscriber(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    sub = await sms_engine.add_subscriber(session, **data)
    await audit_service.write_audit_log(
        session, action="add_sms_subscriber", resource_type="sms_subscriber",
        resource_id=str(sub.id), user_id=current_user.id,
        details={"phone": sub.phone_e164[:6] + "****"},
    )
    return sub


@router.post("/subscribers/{phone}/opt-out")
async def opt_out(
    phone: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    success = await sms_engine.opt_out_subscriber(session, phone)
    if not success:
        raise HTTPException(404, "Subscriber not found")
    return {"opted_out": True}


@router.get("/sequences")
async def list_sequences(
    niche: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return await sms_engine.list_sequences(session, niche=niche)


@router.post("/sequences", status_code=201)
async def create_sequence(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    seq = await sms_engine.create_sequence(session, **data)
    await audit_service.write_audit_log(
        session, action="create_sms_sequence", resource_type="sms_sequence",
        resource_id=str(seq.id), user_id=current_user.id,
        details={"name": seq.name},
    )
    return seq


@router.post("/sequences/{sequence_id}/steps", status_code=201)
async def add_step(
    sequence_id: uuid.UUID,
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    data["sequence_id"] = sequence_id
    return await sms_engine.add_sequence_step(session, **data)


@router.post("/send")
async def send_single(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    subscriber_id = data.get("subscriber_id")
    message = data.get("message")
    if not subscriber_id or not message:
        raise HTTPException(400, "subscriber_id and message required")
    log = await sms_engine.send_sms(session, uuid.UUID(subscriber_id), message, media_url=data.get("media_url"))
    return log


@router.post("/process-sequences")
async def process_sequences(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    return await sms_engine.process_sequence_sends(session)


@router.get("/summary")
async def sms_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await sms_engine.get_sms_summary(session)

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import audit_service, fleet_engine

router = APIRouter(prefix="/fleet", tags=["account-fleet"])


@router.get("/fleets")
async def list_fleets(
    active_only: bool = Query(True),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return await fleet_engine.list_fleets(session, active_only=active_only)


@router.post("/fleets", status_code=201)
async def create_fleet(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    fleet = await fleet_engine.create_fleet(session, **data)
    await audit_service.write_audit_log(
        session, action="create_fleet", resource_type="account_fleet",
        resource_id=str(fleet.id), user_id=current_user.id,
        details={"name": fleet.fleet_name, "language": fleet.language},
    )
    return fleet


@router.get("/fleets/{fleet_id}")
async def get_fleet(
    fleet_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return await fleet_engine.get_fleet(session, fleet_id)


@router.get("/fleets/{fleet_id}/members")
async def list_members(
    fleet_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return await fleet_engine.list_fleet_members(session, fleet_id)


@router.post("/fleets/{fleet_id}/members", status_code=201)
async def add_member(
    fleet_id: uuid.UUID,
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    account_id = data.get("account_id")
    if not account_id:
        raise HTTPException(400, "account_id is required")
    membership = await fleet_engine.add_account_to_fleet(
        session, fleet_id, uuid.UUID(account_id),
        **{k: v for k, v in data.items() if k != "account_id"},
    )
    await audit_service.write_audit_log(
        session, action="add_fleet_member", resource_type="fleet_membership",
        resource_id=str(membership.id), user_id=current_user.id,
        details={"fleet_id": str(fleet_id), "account_id": account_id},
    )
    return membership


@router.delete("/fleets/{fleet_id}/members/{account_id}")
async def remove_member(
    fleet_id: uuid.UUID,
    account_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    success = await fleet_engine.remove_account_from_fleet(session, fleet_id, account_id)
    if not success:
        raise HTTPException(404, "Membership not found")
    return {"removed": True}


@router.post("/clone-jobs", status_code=201)
async def create_clone_job(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    fleet_id = data.get("fleet_id")
    source_post_id = data.get("source_post_id")
    if not fleet_id or not source_post_id:
        raise HTTPException(400, "fleet_id and source_post_id required")
    job = await fleet_engine.create_clone_job(
        session, uuid.UUID(fleet_id), uuid.UUID(source_post_id),
        target_language=data.get("target_language", "en"),
        target_geo=data.get("target_geo"),
        translate_caption=data.get("translate_caption", False),
        stagger_minutes=data.get("stagger_minutes", 30),
    )
    await audit_service.write_audit_log(
        session, action="create_clone_job", resource_type="clone_job",
        resource_id=str(job.id), user_id=current_user.id,
        details={"fleet_id": fleet_id, "targets": job.accounts_targeted},
    )
    return job


@router.get("/clone-jobs")
async def list_clone_jobs(
    fleet_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    fid = uuid.UUID(fleet_id) if fleet_id else None
    return await fleet_engine.list_clone_jobs(session, fleet_id=fid, status=status, limit=limit)


@router.get("/clone-jobs/{job_id}/targets")
async def clone_job_targets(
    job_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return await fleet_engine.get_clone_job_targets(session, job_id)


@router.post("/auto-clone")
async def auto_clone(
    data: dict = {},
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    results = await fleet_engine.auto_clone_winners(
        session,
        min_views=data.get("min_views", 10000),
        min_engagement=data.get("min_engagement", 0.08),
        lookback_days=data.get("lookback_days", 7),
    )
    await audit_service.write_audit_log(
        session, action="auto_clone_winners", resource_type="clone_job",
        resource_id="auto", user_id=current_user.id,
        details={"jobs_created": len(results)},
    )
    return results


@router.get("/summary")
async def fleet_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await fleet_engine.get_fleet_summary(session)

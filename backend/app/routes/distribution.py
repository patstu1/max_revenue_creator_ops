import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db, require_role
from app.models.user import User
from app.schemas.publish import (
    PublishJobCreate,
    PublishJobListResponse,
    PublishJobResponse,
    PublishJobUpdate,
    PublishQueueCreate,
    PublishQueueListResponse,
    PublishQueueResponse,
    PublishQueueUpdate,
)
from app.services.audit_service import write_audit_log
from app.services.distribution import (
    auto_assign_content_to_queues,
    cancel_job,
    create_job,
    create_queue,
    delete_queue,
    execute_job,
    get_job,
    get_queue,
    list_jobs,
    list_queues,
    process_scheduled_jobs,
    queue_stats,
    retry_job,
    update_job,
    update_queue,
)

router = APIRouter(prefix="/distribution", tags=["distribution"])


@router.get("/queues", response_model=PublishQueueListResponse)
async def get_queues(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    account_id: uuid.UUID | None = Query(None),
    platform_id: uuid.UUID | None = Query(None),
    is_active: bool | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_queues(
        session,
        page=page,
        per_page=per_page,
        account_id=account_id,
        platform_id=platform_id,
        is_active=is_active,
    )
    return PublishQueueListResponse(
        items=[PublishQueueResponse.model_validate(q) for q in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("/queues", response_model=PublishQueueResponse, status_code=201)
async def post_queue(
    body: PublishQueueCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    queue = await create_queue(session, body.model_dump())
    await write_audit_log(
        session=session,
        action="distribution_queue_create",
        resource_type="publish_queue",
        resource_id=str(queue.id),
        user_id=current_user.id,
        details={"name": queue.name, "mode": queue.mode},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PublishQueueResponse.model_validate(queue)


@router.get("/queues/{queue_id}", response_model=PublishQueueResponse)
async def get_queue_detail(
    queue_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    queue = await get_queue(session, queue_id)
    if queue is None:
        raise HTTPException(status_code=404, detail="Queue not found")
    return PublishQueueResponse.model_validate(queue)


@router.put("/queues/{queue_id}", response_model=PublishQueueResponse)
async def put_queue(
    queue_id: uuid.UUID,
    body: PublishQueueUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    queue = await update_queue(session, queue_id, body.model_dump(exclude_unset=True))
    if queue is None:
        raise HTTPException(status_code=404, detail="Queue not found")
    await write_audit_log(
        session=session,
        action="distribution_queue_update",
        resource_type="publish_queue",
        resource_id=str(queue.id),
        user_id=current_user.id,
        details={"updated_fields": list(body.model_dump(exclude_unset=True).keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PublishQueueResponse.model_validate(queue)


@router.delete("/queues/{queue_id}", status_code=204)
async def remove_queue(
    queue_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await delete_queue(session, queue_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Queue not found")
    await write_audit_log(
        session=session,
        action="distribution_queue_delete",
        resource_type="publish_queue",
        resource_id=str(queue_id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/jobs", response_model=PublishJobListResponse)
async def get_jobs(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    queue_id: uuid.UUID | None = Query(None),
    account_id: uuid.UUID | None = Query(None),
    status: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_jobs(
        session,
        page=page,
        per_page=per_page,
        queue_id=queue_id,
        account_id=account_id,
        status=status,
    )
    return PublishJobListResponse(
        items=[PublishJobResponse.model_validate(j) for j in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("/jobs", response_model=PublishJobResponse, status_code=201)
async def post_job(
    body: PublishJobCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        job = await create_job(
            session,
            body.model_dump(),
            enforce_rules=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    await write_audit_log(
        session=session,
        action="distribution_job_create",
        resource_type="publish_job",
        resource_id=str(job.id),
        user_id=current_user.id,
        details={"queue_id": str(job.queue_id), "account_id": str(job.account_id)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PublishJobResponse.model_validate(job)


@router.get("/jobs/{job_id}", response_model=PublishJobResponse)
async def get_job_detail(
    job_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = await get_job(session, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return PublishJobResponse.model_validate(job)


@router.put("/jobs/{job_id}", response_model=PublishJobResponse)
async def put_job(
    job_id: uuid.UUID,
    body: PublishJobUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = await update_job(session, job_id, body.model_dump(exclude_unset=True))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    await write_audit_log(
        session=session,
        action="distribution_job_update",
        resource_type="publish_job",
        resource_id=str(job.id),
        user_id=current_user.id,
        details={"updated_fields": list(body.model_dump(exclude_unset=True).keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PublishJobResponse.model_validate(job)


@router.post("/jobs/{job_id}/execute", response_model=PublishJobResponse)
async def post_execute_job(
    job_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        job = await execute_job(session, job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    await write_audit_log(
        session=session,
        action="distribution_job_execute",
        resource_type="publish_job",
        resource_id=str(job.id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PublishJobResponse.model_validate(job)


@router.post("/jobs/{job_id}/retry", response_model=PublishJobResponse)
async def post_retry_job(
    job_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        job = await retry_job(session, job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    await write_audit_log(
        session=session,
        action="distribution_job_retry",
        resource_type="publish_job",
        resource_id=str(job.id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PublishJobResponse.model_validate(job)


@router.post("/jobs/{job_id}/cancel", response_model=PublishJobResponse)
async def post_cancel_job(
    job_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        job = await cancel_job(session, job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    await write_audit_log(
        session=session,
        action="distribution_job_cancel",
        resource_type="publish_job",
        resource_id=str(job.id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PublishJobResponse.model_validate(job)


@router.post("/auto-assign")
async def post_auto_assign(
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    assignments = await auto_assign_content_to_queues(session)
    await write_audit_log(
        session=session,
        action="distribution_auto_assign",
        resource_type="distribution",
        user_id=current_user.id,
        details={"assigned_count": len(assignments)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return {"assigned_count": len(assignments), "assignments": assignments}


@router.post("/process-scheduled")
async def post_process_scheduled(
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    executed_ids = await process_scheduled_jobs(session)
    await write_audit_log(
        session=session,
        action="distribution_process_scheduled",
        resource_type="distribution",
        user_id=current_user.id,
        details={"executed_count": len(executed_ids)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return {"executed_count": len(executed_ids), "executed_job_ids": executed_ids}


@router.get("/stats")
async def get_stats(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stats = await queue_stats(session)
    return {"queues": stats}

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.schemas.batch_generation import (
    BatchGenerationJobCreate,
    BatchGenerationJobListResponse,
    BatchGenerationJobResponse,
    BatchSummary,
)
from app.services import audit_service, batch_content_engine

router = APIRouter(prefix="/batch-generation", tags=["batch-generation"])


@router.post("", response_model=BatchGenerationJobResponse, status_code=201)
async def create_batch_job(
    body: BatchGenerationJobCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    job = await batch_content_engine.create_batch_job(
        session,
        name=body.name,
        niche_id=body.niche_id,
        platform_id=body.platform_id,
        offer_id=body.offer_id,
        target_count=body.target_count,
        auto_approve=body.auto_approve,
        auto_qc=body.auto_qc,
        risk_threshold=body.risk_threshold,
        prompt_config=body.prompt_config,
        created_by_id=current_user.id,
    )
    await audit_service.write_audit_log(
        session,
        action="create_batch_generation_job",
        resource_type="batch_generation_job",
        resource_id=str(job.id),
        user_id=current_user.id,
        details={"name": body.name, "target_count": body.target_count},
    )
    return job


@router.post("/{job_id}/run", response_model=BatchGenerationJobResponse)
async def run_batch_job(
    job_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    try:
        job = await batch_content_engine.run_batch_generation(session, job_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await audit_service.write_audit_log(
        session,
        action="run_batch_generation",
        resource_type="batch_generation_job",
        resource_id=str(job_id),
        user_id=current_user.id,
        details={
            "completed": job.completed_count,
            "failed": job.failed_count,
        },
    )
    return job


@router.get("", response_model=BatchGenerationJobListResponse)
async def list_batch_jobs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await batch_content_engine.list_batch_jobs(
        session, page=page, per_page=per_page, status=status
    )
    return BatchGenerationJobListResponse(
        items=items, total=total, page=page, per_page=per_page
    )


@router.get("/summary", response_model=BatchSummary)
async def get_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    data = await batch_content_engine.get_batch_summary(session)
    return BatchSummary(**data)


@router.get("/{job_id}", response_model=BatchGenerationJobResponse)
async def get_batch_job(
    job_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    job = await batch_content_engine.get_batch_job(session, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Batch generation job not found")
    return job

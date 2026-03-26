import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.schemas.posting_schedule import (
    AccountPostingScheduleResponse,
    OptimalPostingWindowResponse,
    PostingScheduleSummary,
    PostingTimeAnalysisResponse,
)
from app.services import audit_service, posting_time_optimizer

router = APIRouter(prefix="/posting-optimizer", tags=["posting-optimizer"])


@router.post("/analyze")
async def run_posting_time_analysis(
    account_id: uuid.UUID | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    results = await posting_time_optimizer.analyze_posting_times(
        session, account_id=account_id
    )
    await audit_service.write_audit_log(
        session,
        action="analyze_posting_times",
        resource_type="posting_optimizer",
        user_id=current_user.id,
        details={"accounts_processed": len(results)},
    )
    return {"accounts_processed": len(results), "results": results}


@router.get("/summary", response_model=PostingScheduleSummary)
async def get_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    data = await posting_time_optimizer.get_posting_schedule_summary(session)
    return PostingScheduleSummary(
        accounts_analyzed=data["accounts_analyzed"],
        total_windows=data["total_windows"],
        last_analysis_at=data["last_analysis_at"],
    )


@router.get(
    "/windows/{account_id}",
    response_model=list[OptimalPostingWindowResponse],
)
async def get_optimal_windows(
    account_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    windows = await posting_time_optimizer.get_optimal_windows(session, account_id)
    return windows


@router.get(
    "/heatmap/{account_id}",
    response_model=list[PostingTimeAnalysisResponse],
)
async def get_heatmap(
    account_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    heatmap = await posting_time_optimizer.get_posting_heatmap(session, account_id)
    return heatmap


@router.get("/next-slot/{account_id}")
async def get_next_optimal_slot(
    account_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    slot = await posting_time_optimizer.get_next_optimal_slot(session, account_id)
    if slot is None:
        raise HTTPException(
            status_code=404,
            detail="No optimal posting windows found. Run analysis first.",
        )
    return slot

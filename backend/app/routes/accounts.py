import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.account import (
    AccountBoardItem,
    AccountBoardResponse,
    AccountChecklistItem,
    AccountChecklistUpdateRequest,
    AccountCreate,
    AccountDetailResponse,
    AccountForecastResponse,
    AccountForecastRow,
    AccountHealthEventResponse,
    AccountHealthHeatmapCell,
    AccountHealthHeatmapResponse,
    AccountHealthRecalcResponse,
    AccountHealthSuggestion,
    AccountHealthSuggestionResponse,
    AccountListResponse,
    AccountPlanningUpdateRequest,
    AccountResponse,
    AccountStageHistoryResponse,
    AccountTransitionRequest,
    AccountUpdate,
    WarmupScheduleRequest,
)
from app.services.account_health import (
    health_heatmap,
    health_timeline,
    recalculate_account_health,
    redistribution_suggestions,
)
from app.services.account_lifecycle import (
    account_history,
    apply_warmup_schedule,
    create_account,
    delete_account,
    demand_forecast,
    eligibility_by_stage,
    get_account,
    list_accounts,
    pending_creation_queue,
    stage_board,
    transition_stage,
    update_account,
    update_planning_workflow,
    update_setup_checklist,
)
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("", response_model=AccountListResponse)
async def get_accounts(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    search: str | None = Query(None),
    stage: str | None = Query(None),
    platform_id: uuid.UUID | None = Query(None),
    niche_id: uuid.UUID | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_accounts(
        session,
        page=page,
        per_page=per_page,
        search=search,
        stage=stage,
        platform_id=platform_id,
        niche_id=niche_id,
    )
    return AccountListResponse(
        items=[AccountResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("", response_model=AccountResponse, status_code=201)
async def post_account(
    body: AccountCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    account = await create_account(session, body.model_dump())
    await write_audit_log(
        session=session,
        action="account_create",
        resource_type="account",
        resource_id=str(account.id),
        user_id=current_user.id,
        details={"username": account.username, "stage": account.stage},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AccountResponse.model_validate(account)


@router.get("/board", response_model=AccountBoardResponse)
async def get_board(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    board = await stage_board(session)
    serialized = {
        stage: [AccountBoardItem.model_validate(item) for item in items]
        for stage, items in board.items()
    }
    return AccountBoardResponse(stages=serialized)


@router.get("/pending-creation", response_model=list[AccountResponse])
async def get_pending_creation(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    queue = await pending_creation_queue(session)
    return [AccountResponse.model_validate(item) for item in queue]


@router.get("/forecast/demand", response_model=AccountForecastResponse)
async def get_demand_forecast(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = await demand_forecast(session)
    return AccountForecastResponse(items=[AccountForecastRow(**item) for item in items])


@router.get("/{account_id}", response_model=AccountDetailResponse)
async def get_account_detail(
    account_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    account = await get_account(session, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    history = await account_history(session, account.id)
    eligibility = eligibility_by_stage(account.stage)
    return AccountDetailResponse(
        account=AccountResponse.model_validate(account),
        history=[AccountStageHistoryResponse.model_validate(h) for h in history],
        eligibility=eligibility,
    )


@router.put("/{account_id}", response_model=AccountResponse)
async def put_account(
    account_id: uuid.UUID,
    body: AccountUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    account = await update_account(session, account_id, body.model_dump(exclude_unset=True))
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    await write_audit_log(
        session=session,
        action="account_update",
        resource_type="account",
        resource_id=str(account.id),
        user_id=current_user.id,
        details={"updated_fields": list(body.model_dump(exclude_unset=True).keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AccountResponse.model_validate(account)


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_account(
    account_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await delete_account(session, account_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Account not found")
    await write_audit_log(
        session=session,
        action="account_delete",
        resource_type="account",
        resource_id=str(account_id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/{account_id}/transition", response_model=AccountResponse)
async def post_transition(
    account_id: uuid.UUID,
    body: AccountTransitionRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        account = await transition_stage(
            session,
            account_id=account_id,
            to_stage=body.to_stage.value,
            reason=body.reason,
            changed_by_id=current_user.id,
        )
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            raise HTTPException(status_code=404, detail=message)
        raise HTTPException(status_code=400, detail=message)

    await write_audit_log(
        session=session,
        action="account_transition",
        resource_type="account",
        resource_id=str(account.id),
        user_id=current_user.id,
        details={"to_stage": body.to_stage.value, "reason": body.reason},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AccountResponse.model_validate(account)


@router.post("/{account_id}/warmup-schedule", response_model=AccountResponse)
async def post_warmup_schedule(
    account_id: uuid.UUID,
    body: WarmupScheduleRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        account = await apply_warmup_schedule(session, account_id=account_id, days=body.days)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    await write_audit_log(
        session=session,
        action="account_warmup_schedule_generate",
        resource_type="account",
        resource_id=str(account.id),
        user_id=current_user.id,
        details={"days": body.days},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AccountResponse.model_validate(account)


@router.put("/{account_id}/checklist", response_model=AccountResponse)
async def put_checklist(
    account_id: uuid.UUID,
    body: AccountChecklistUpdateRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = [AccountChecklistItem.model_validate(i).model_dump() for i in body.items]
    try:
        account = await update_setup_checklist(session, account_id=account_id, checklist=items)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    await write_audit_log(
        session=session,
        action="account_checklist_update",
        resource_type="account",
        resource_id=str(account.id),
        user_id=current_user.id,
        details={"item_count": len(items)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AccountResponse.model_validate(account)


@router.put("/{account_id}/planning", response_model=AccountResponse)
async def put_planning(
    account_id: uuid.UUID,
    body: AccountPlanningUpdateRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        account = await update_planning_workflow(
            session,
            account_id=account_id,
            planning=body.planning,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    await write_audit_log(
        session=session,
        action="account_planning_update",
        resource_type="account",
        resource_id=str(account.id),
        user_id=current_user.id,
        details={"planning_keys": list((body.planning or {}).keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AccountResponse.model_validate(account)


@router.get("/{account_id}/history", response_model=list[AccountStageHistoryResponse])
async def get_history(
    account_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    account = await get_account(session, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    rows = await account_history(session, account_id)
    return [AccountStageHistoryResponse.model_validate(item) for item in rows]


@router.get("/{account_id}/eligibility")
async def get_eligibility(
    account_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    account = await get_account(session, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return eligibility_by_stage(account.stage)


@router.post("/ops/health/recalculate", response_model=AccountHealthRecalcResponse)
async def post_recalculate_health(
    request: Request,
    account_id: uuid.UUID | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        events = await recalculate_account_health(session, account_id=account_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    await write_audit_log(
        session=session,
        action="account_health_recalculate",
        resource_type="account_health",
        resource_id=str(account_id) if account_id else None,
        user_id=current_user.id,
        details={"updated_count": len(events)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AccountHealthRecalcResponse(
        updated_count=len(events),
        event_ids=[str(e.id) for e in events],
    )


@router.get("/ops/health/heatmap", response_model=AccountHealthHeatmapResponse)
async def get_health_heatmap(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = await health_heatmap(session)
    return AccountHealthHeatmapResponse(
        items=[AccountHealthHeatmapCell(**item) for item in items]
    )


@router.get("/ops/health/suggestions", response_model=AccountHealthSuggestionResponse)
async def get_health_suggestions(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = await redistribution_suggestions(session)
    return AccountHealthSuggestionResponse(
        items=[AccountHealthSuggestion(**item) for item in items]
    )


@router.get("/{account_id}/health/timeline", response_model=list[AccountHealthEventResponse])
async def get_health_timeline(
    account_id: uuid.UUID,
    limit: int = Query(30, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    account = await get_account(session, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    rows = await health_timeline(session, account_id=account_id, limit=limit)
    return [AccountHealthEventResponse.model_validate(item) for item in rows]

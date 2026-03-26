import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.schemas.hook_mutation import (
    HookMutationBatchResponse,
    HookMutationCreate,
    HookMutationListResponse,
    HookMutationResponse,
    HookMutationStatusUpdate,
)
from app.services import audit_service, hook_mutation_engine

router = APIRouter(prefix="/hook-mutations", tags=["hook-mutations"])


@router.post("", response_model=HookMutationBatchResponse, status_code=201)
async def generate_mutations(
    body: HookMutationCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        mutations = await hook_mutation_engine.generate_hook_mutations(
            session,
            source_content_package_id=body.source_content_package_id,
            mutation_count=body.mutation_count,
            mutation_strategy=body.mutation_strategy,
            created_by_id=current_user.id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await audit_service.write_audit_log(
        session,
        action="generate_hook_mutations",
        resource_type="hook_mutation",
        user_id=current_user.id,
        details={
            "source_package_id": str(body.source_content_package_id),
            "count": len(mutations),
            "strategy": body.mutation_strategy,
        },
    )

    return HookMutationBatchResponse(
        source_hook=mutations[0].source_hook if mutations else "",
        mutations=mutations,
        count=len(mutations),
    )


@router.get("", response_model=HookMutationListResponse)
async def list_mutations(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    status: str | None = Query(None),
    source_package_id: uuid.UUID | None = Query(None),
    strategy: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await hook_mutation_engine.list_hook_mutations(
        session,
        page=page,
        per_page=per_page,
        status=status,
        source_package_id=source_package_id,
        strategy=strategy,
    )
    return HookMutationListResponse(
        items=items, total=total, page=page, per_page=per_page
    )


@router.get("/strategies")
async def get_strategies(
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    return await hook_mutation_engine.get_mutation_strategies()


@router.get("/{mutation_id}", response_model=HookMutationResponse)
async def get_mutation(
    mutation_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    mutation = await hook_mutation_engine.get_hook_mutation(session, mutation_id)
    if mutation is None:
        raise HTTPException(status_code=404, detail="Hook mutation not found")
    return mutation


@router.put("/{mutation_id}/status", response_model=HookMutationResponse)
async def update_mutation_status(
    mutation_id: uuid.UUID,
    body: HookMutationStatusUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    mutation = await hook_mutation_engine.update_mutation_status(
        session, mutation_id=mutation_id, status=body.status.value
    )
    if mutation is None:
        raise HTTPException(status_code=404, detail="Hook mutation not found")

    await audit_service.write_audit_log(
        session,
        action="update_hook_mutation_status",
        resource_type="hook_mutation",
        resource_id=str(mutation_id),
        user_id=current_user.id,
        details={"status": body.status.value},
    )
    return mutation

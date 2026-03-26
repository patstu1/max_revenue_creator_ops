import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.schemas.split_test import (
    SplitTestCreate,
    SplitTestListResponse,
    SplitTestResponse,
    SplitTestVariantMetricsUpdate,
    SplitTestVariantResponse,
)
from app.services import audit_service, split_test_engine

router = APIRouter(prefix="/split-tests", tags=["split-tests"])


@router.post("", response_model=SplitTestResponse, status_code=201)
async def create_split_test(
    body: SplitTestCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    test = await split_test_engine.create_split_test(
        session,
        name=body.name,
        entity_type=body.entity_type.value,
        niche_id=body.niche_id,
        platform_id=body.platform_id,
        content_package_id=body.content_package_id,
        min_sample_size=body.min_sample_size,
        confidence_threshold=body.confidence_threshold,
        winning_metric=body.winning_metric,
        variants_data=[v.model_dump() for v in body.variants],
        config=body.config,
        created_by_id=current_user.id,
    )
    await audit_service.write_audit_log(
        session,
        action="create_split_test",
        resource_type="split_test",
        resource_id=str(test.id),
        user_id=current_user.id,
        details={"name": body.name, "entity_type": body.entity_type.value},
    )
    return test


@router.get("", response_model=SplitTestListResponse)
async def list_split_tests(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
    entity_type: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    items, total = await split_test_engine.list_split_tests(
        session, page=page, per_page=per_page, status=status, entity_type=entity_type
    )
    return SplitTestListResponse(items=items, total=total, page=page, per_page=per_page)


@router.get("/{test_id}", response_model=SplitTestResponse)
async def get_split_test(
    test_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    test = await split_test_engine.get_split_test(session, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Split test not found")
    return test


@router.post("/{test_id}/start", response_model=SplitTestResponse)
async def start_split_test(
    test_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    try:
        test = await split_test_engine.start_split_test(session, test_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await audit_service.write_audit_log(
        session,
        action="start_split_test",
        resource_type="split_test",
        resource_id=str(test_id),
        user_id=current_user.id,
    )
    return test


@router.post("/{test_id}/evaluate", response_model=SplitTestResponse)
async def evaluate_split_test(
    test_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        test = await split_test_engine.evaluate_split_test(session, test_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return test


@router.post("/{test_id}/cancel", response_model=SplitTestResponse)
async def cancel_split_test(
    test_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    try:
        test = await split_test_engine.cancel_split_test(session, test_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await audit_service.write_audit_log(
        session,
        action="cancel_split_test",
        resource_type="split_test",
        resource_id=str(test_id),
        user_id=current_user.id,
    )
    return test


@router.put(
    "/variants/{variant_id}/metrics",
    response_model=SplitTestVariantResponse,
)
async def update_variant_metrics(
    variant_id: uuid.UUID,
    body: SplitTestVariantMetricsUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        variant = await split_test_engine.update_variant_metrics(
            session,
            variant_id=variant_id,
            impressions=body.impressions,
            clicks=body.clicks,
            conversions=body.conversions,
            revenue=body.revenue,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return variant


@router.post("/evaluate-all")
async def evaluate_all_running(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    results = await split_test_engine.evaluate_all_running_tests(session)
    return {"evaluated": len(results), "results": results}

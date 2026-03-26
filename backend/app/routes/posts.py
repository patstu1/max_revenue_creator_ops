import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.post import (
    AnalyticsResponse,
    PostCreate,
    PostListResponse,
    PostMetricCreate,
    PostMetricListResponse,
    PostMetricResponse,
    PostResponse,
    PostUpdate,
)
from app.services.audit_service import write_audit_log
from app.services.post_analytics import (
    analytics_summary,
    create_post,
    get_post,
    ingest_post_metric,
    list_post_metrics,
    list_posts,
    update_post,
)

router = APIRouter(prefix="/posts", tags=["posts"])


@router.get("", response_model=PostListResponse)
async def get_posts(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    account_id: uuid.UUID | None = Query(None),
    platform_id: uuid.UUID | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_posts(
        session,
        page=page,
        per_page=per_page,
        account_id=account_id,
        platform_id=platform_id,
        status=status_filter,
    )
    return PostListResponse(
        items=[PostResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("", response_model=PostResponse, status_code=201)
async def post_post(
    body: PostCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = await create_post(session, body.model_dump())
    await write_audit_log(
        session=session,
        action="post_create",
        resource_type="post",
        resource_id=str(post.id),
        user_id=current_user.id,
        details={"account_id": str(post.account_id)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PostResponse.model_validate(post)


@router.put("/{post_id}", response_model=PostResponse)
async def put_post(
    post_id: uuid.UUID,
    body: PostUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = await update_post(session, post_id, body.model_dump(exclude_unset=True))
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    await write_audit_log(
        session=session,
        action="post_update",
        resource_type="post",
        resource_id=str(post.id),
        user_id=current_user.id,
        details={"fields": list(body.model_dump(exclude_unset=True).keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PostResponse.model_validate(post)


@router.get("/metrics", response_model=PostMetricListResponse)
async def get_metrics(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    post_id: uuid.UUID | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_post_metrics(
        session,
        page=page,
        per_page=per_page,
        post_id=post_id,
    )
    return PostMetricListResponse(
        items=[PostMetricResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("/metrics", response_model=PostMetricResponse, status_code=201)
async def post_metric(
    body: PostMetricCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = await get_post(session, body.post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    metric = await ingest_post_metric(session, body.model_dump())
    await write_audit_log(
        session=session,
        action="post_metric_ingest",
        resource_type="post_metric",
        resource_id=str(metric.id),
        user_id=current_user.id,
        details={"post_id": str(metric.post_id)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return PostMetricResponse.model_validate(metric)


@router.get("/analytics/summary", response_model=AnalyticsResponse)
async def get_analytics_summary(
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    compare: bool = Query(False),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    end = end_date or datetime.now(timezone.utc)
    start = start_date or (end - timedelta(days=29))
    try:
        payload = await analytics_summary(
            session,
            start=start,
            end=end,
            include_comparison=compare,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return AnalyticsResponse(**payload)

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db
from app.models.trend_item import TrendItem
from app.models.trend_source import TrendSource
from app.models.user import User
from app.schemas.trend import (
    TrendItemListResponse,
    TrendItemResponse,
    TrendSourceCreate,
    TrendSourceListResponse,
    TrendSourceResponse,
    TrendSourceUpdate,
)
from app.services import trend_source_service
from app.services.trend_adapters.registry import ADAPTER_INFO
from app.services.trend_ingestion import ingest_from_source

router = APIRouter(prefix="/trends", tags=["trends"])


@router.get("/adapters")
async def list_adapters(current_user: User = Depends(get_current_user)):
    return {"adapters": ADAPTER_INFO}


@router.get("/sources", response_model=TrendSourceListResponse)
async def list_sources(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    is_active: bool | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sources, total = await trend_source_service.list_sources(
        session, page, per_page, is_active
    )
    items = []
    for s in sources:
        count = await trend_source_service.get_source_item_count(session, s.id)
        items.append(
            TrendSourceResponse(
                id=s.id,
                name=s.name,
                platform_id=s.platform_id,
                source_type=s.source_type,
                url=s.url,
                config=s.config,
                is_active=s.is_active,
                last_ingested_at=s.last_ingested_at,
                created_at=s.created_at,
                updated_at=s.updated_at,
                item_count=count,
            )
        )
    return TrendSourceListResponse(items=items, total=total, page=page, per_page=per_page)


@router.post("/sources", response_model=TrendSourceResponse, status_code=201)
async def create_source(
    body: TrendSourceCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    source = await trend_source_service.create_source(
        session, body.model_dump(exclude_unset=True)
    )
    return TrendSourceResponse(
        id=source.id,
        name=source.name,
        platform_id=source.platform_id,
        source_type=source.source_type,
        url=source.url,
        config=source.config,
        is_active=source.is_active,
        last_ingested_at=source.last_ingested_at,
        created_at=source.created_at,
        updated_at=source.updated_at,
        item_count=0,
    )


@router.get("/sources/{source_id}", response_model=TrendSourceResponse)
async def get_source(
    source_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    source = await trend_source_service.get_source(session, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")
    count = await trend_source_service.get_source_item_count(session, source.id)
    return TrendSourceResponse(
        id=source.id,
        name=source.name,
        platform_id=source.platform_id,
        source_type=source.source_type,
        url=source.url,
        config=source.config,
        is_active=source.is_active,
        last_ingested_at=source.last_ingested_at,
        created_at=source.created_at,
        updated_at=source.updated_at,
        item_count=count,
    )


@router.put("/sources/{source_id}", response_model=TrendSourceResponse)
async def update_source(
    source_id: uuid.UUID,
    body: TrendSourceUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    source = await trend_source_service.update_source(
        session, source_id, body.model_dump(exclude_unset=True)
    )
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")
    count = await trend_source_service.get_source_item_count(session, source.id)
    return TrendSourceResponse(
        id=source.id,
        name=source.name,
        platform_id=source.platform_id,
        source_type=source.source_type,
        url=source.url,
        config=source.config,
        is_active=source.is_active,
        last_ingested_at=source.last_ingested_at,
        created_at=source.created_at,
        updated_at=source.updated_at,
        item_count=count,
    )


@router.delete("/sources/{source_id}", status_code=204)
async def delete_source(
    source_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await trend_source_service.delete_source(session, source_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Source not found")


@router.post("/sources/{source_id}/ingest")
async def trigger_ingest(
    source_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await ingest_from_source(session, source_id)
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.get("/items", response_model=TrendItemListResponse)
async def list_items(
    page: int = Query(1, ge=1),
    per_page: int = Query(30, ge=1, le=100),
    source_id: uuid.UUID | None = Query(None),
    platform_id: uuid.UUID | None = Query(None),
    niche_id: uuid.UUID | None = Query(None),
    search: str | None = Query(None),
    is_processed: bool | None = Query(None),
    min_score: float | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count_stmt = select(func.count(TrendItem.id))
    data_stmt = select(TrendItem).order_by(desc(TrendItem.trending_score), desc(TrendItem.discovered_at))

    if source_id:
        count_stmt = count_stmt.where(TrendItem.source_id == source_id)
        data_stmt = data_stmt.where(TrendItem.source_id == source_id)
    if platform_id:
        count_stmt = count_stmt.where(TrendItem.platform_id == platform_id)
        data_stmt = data_stmt.where(TrendItem.platform_id == platform_id)
    if niche_id:
        count_stmt = count_stmt.where(TrendItem.niche_id == niche_id)
        data_stmt = data_stmt.where(TrendItem.niche_id == niche_id)
    if is_processed is not None:
        count_stmt = count_stmt.where(TrendItem.is_processed == is_processed)
        data_stmt = data_stmt.where(TrendItem.is_processed == is_processed)
    if min_score is not None:
        count_stmt = count_stmt.where(TrendItem.trending_score >= min_score)
        data_stmt = data_stmt.where(TrendItem.trending_score >= min_score)
    if search:
        like_pattern = f"%{search}%"
        count_stmt = count_stmt.where(TrendItem.title.ilike(like_pattern))
        data_stmt = data_stmt.where(TrendItem.title.ilike(like_pattern))

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    result = await session.execute(data_stmt.offset(offset).limit(per_page))
    items = result.scalars().all()

    return TrendItemListResponse(
        items=[
            TrendItemResponse(
                id=i.id,
                source_id=i.source_id,
                platform_id=i.platform_id,
                niche_id=i.niche_id,
                title=i.title,
                description=i.description,
                url=i.url,
                external_id=i.external_id,
                trending_score=i.trending_score,
                freshness_score=i.freshness_score,
                extra_data=i.extra_data,
                tags=i.tags,
                is_processed=i.is_processed,
                dedupe_hash=i.dedupe_hash,
                discovered_at=i.discovered_at,
                created_at=i.created_at,
                updated_at=i.updated_at,
            )
            for i in items
        ],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/items/{item_id}", response_model=TrendItemResponse)
async def get_item(
    item_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(TrendItem).where(TrendItem.id == item_id)
    result = await session.execute(stmt)
    item = result.scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Trend item not found")
    return TrendItemResponse(
        id=item.id,
        source_id=item.source_id,
        platform_id=item.platform_id,
        niche_id=item.niche_id,
        title=item.title,
        description=item.description,
        url=item.url,
        external_id=item.external_id,
        trending_score=item.trending_score,
        freshness_score=item.freshness_score,
        extra_data=item.extra_data,
        tags=item.tags,
        is_processed=item.is_processed,
        dedupe_hash=item.dedupe_hash,
        discovered_at=item.discovered_at,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )

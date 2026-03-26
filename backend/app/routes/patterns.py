import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db
from app.models.extracted_pattern import ExtractedPattern
from app.models.pattern_cluster import PatternCluster
from app.models.user import User
from app.schemas.pattern import (
    ExtractedPatternListResponse,
    ExtractedPatternResponse,
    PatternClusterListResponse,
    PatternClusterResponse,
    PatternDailyWinnerReportResponse,
    PatternLeaderboardEntry,
    PatternLeaderboardResponse,
)
from app.services.pattern_extraction import (
    extract_patterns_from_trends,
    get_latest_daily_winner_report,
    run_daily_winner_report,
)

router = APIRouter(prefix="/patterns", tags=["patterns"])


@router.post("/extract/run")
async def run_extraction(
    limit: int = Query(100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await extract_patterns_from_trends(session, limit=limit)


@router.get("", response_model=ExtractedPatternListResponse)
async def list_patterns(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    cluster_id: uuid.UUID | None = Query(None),
    trend_item_id: uuid.UUID | None = Query(None),
    search: str | None = Query(None),
    hook_type: str | None = Query(None),
    topic_category: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count_stmt = select(func.count(ExtractedPattern.id))
    data_stmt = select(ExtractedPattern).order_by(
        desc(ExtractedPattern.monetization_suitability_score),
        desc(ExtractedPattern.created_at),
    )

    if cluster_id:
        count_stmt = count_stmt.where(ExtractedPattern.cluster_id == cluster_id)
        data_stmt = data_stmt.where(ExtractedPattern.cluster_id == cluster_id)
    if trend_item_id:
        count_stmt = count_stmt.where(ExtractedPattern.trend_item_id == trend_item_id)
        data_stmt = data_stmt.where(ExtractedPattern.trend_item_id == trend_item_id)
    if hook_type:
        count_stmt = count_stmt.where(ExtractedPattern.hook_type == hook_type)
        data_stmt = data_stmt.where(ExtractedPattern.hook_type == hook_type)
    if topic_category:
        count_stmt = count_stmt.where(ExtractedPattern.topic_category == topic_category)
        data_stmt = data_stmt.where(ExtractedPattern.topic_category == topic_category)
    if search:
        like_pattern = f"%{search}%"
        count_stmt = count_stmt.where(
            ExtractedPattern.topic_category.ilike(like_pattern)
            | ExtractedPattern.hook_type.ilike(like_pattern)
            | ExtractedPattern.narrative_format.ilike(like_pattern)
            | ExtractedPattern.cta_style.ilike(like_pattern)
        )
        data_stmt = data_stmt.where(
            ExtractedPattern.topic_category.ilike(like_pattern)
            | ExtractedPattern.hook_type.ilike(like_pattern)
            | ExtractedPattern.narrative_format.ilike(like_pattern)
            | ExtractedPattern.cta_style.ilike(like_pattern)
        )

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    patterns = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()

    return ExtractedPatternListResponse(
        items=[ExtractedPatternResponse.model_validate(p) for p in patterns],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/clusters/list", response_model=PatternClusterListResponse)
async def list_clusters(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    search: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count_stmt = select(func.count(PatternCluster.id))
    data_stmt = select(PatternCluster).order_by(
        desc(PatternCluster.avg_score), desc(PatternCluster.pattern_count)
    )

    if search:
        like_pattern = f"%{search}%"
        count_stmt = count_stmt.where(PatternCluster.name.ilike(like_pattern))
        data_stmt = data_stmt.where(PatternCluster.name.ilike(like_pattern))

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    clusters = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()

    return PatternClusterListResponse(
        items=[PatternClusterResponse.model_validate(c) for c in clusters],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/leaderboard/top", response_model=PatternLeaderboardResponse)
async def leaderboard(
    dimension: str = Query(
        "hook_type",
        pattern="^(hook_type|topic_category|narrative_format|cta_style|asset_type)$",
    ),
    limit: int = Query(10, ge=1, le=50),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dimension_column_map = {
        "hook_type": ExtractedPattern.hook_type,
        "topic_category": ExtractedPattern.topic_category,
        "narrative_format": ExtractedPattern.narrative_format,
        "cta_style": ExtractedPattern.cta_style,
        "asset_type": ExtractedPattern.asset_type,
    }
    col = dimension_column_map[dimension]

    stmt = (
        select(
            col.label("key"),
            func.count(ExtractedPattern.id).label("count"),
            func.avg(ExtractedPattern.monetization_suitability_score).label(
                "avg_monetization_score"
            ),
            func.avg(ExtractedPattern.buyer_intent_score).label("avg_buyer_intent_score"),
            func.avg(ExtractedPattern.platform_fit_score).label("avg_platform_fit_score"),
        )
        .group_by(col)
        .having(col.is_not(None))
        .order_by(
            desc(func.avg(ExtractedPattern.monetization_suitability_score)),
            desc(func.count(ExtractedPattern.id)),
        )
        .limit(limit)
    )
    rows = (await session.execute(stmt)).all()

    return PatternLeaderboardResponse(
        dimension=dimension,
        items=[
            PatternLeaderboardEntry(
                key=str(r.key),
                count=int(r.count),
                avg_monetization_score=round(float(r.avg_monetization_score or 0.0), 4),
                avg_buyer_intent_score=round(float(r.avg_buyer_intent_score or 0.0), 4),
                avg_platform_fit_score=round(float(r.avg_platform_fit_score or 0.0), 4),
            )
            for r in rows
        ],
    )


@router.post("/daily-winner/run", response_model=PatternDailyWinnerReportResponse)
async def run_daily_report(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = await run_daily_winner_report(session)
    return PatternDailyWinnerReportResponse.model_validate(report)


@router.get("/daily-winner/latest", response_model=PatternDailyWinnerReportResponse)
async def get_daily_report(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = await get_latest_daily_winner_report(session)
    return PatternDailyWinnerReportResponse.model_validate(report)


@router.get("/{pattern_id}", response_model=ExtractedPatternResponse)
async def get_pattern(
    pattern_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pattern = (
        await session.execute(select(ExtractedPattern).where(ExtractedPattern.id == pattern_id))
    ).scalar_one_or_none()
    if pattern is None:
        raise HTTPException(status_code=404, detail="Pattern not found")
    return ExtractedPatternResponse.model_validate(pattern)

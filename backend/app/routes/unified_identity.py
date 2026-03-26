"""Unified identity, LTV, segments, and admin timeline/attribution APIs."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.schemas.unified_identity import (
    AttributionChainResponse,
    AttributionStep,
    IngestEventRequest,
    LifecycleUpdate,
    LTVMetricsResponse,
    MergeIdentitiesRequest,
    RecordUserRevenueRequest,
    SegmentListResponse,
    SegmentMemberResponse,
    TimelineResponse,
    UnifiedUserProfileResponse,
    UserEventResponse,
    UserIdentityResponse,
)
from app.services import audit_service
from app.services.ltv_user_service import compute_ltv_metrics
from app.services.segmentation_engine import refresh_segments_for_user
from app.services.unified_identity_service import (
    get_profile,
    ingest_event,
    list_identities,
    list_timeline_events,
    list_user_revenue_rows,
    merge_unified_users,
    query_segment_members,
    record_user_revenue,
    update_lifecycle,
)

router = APIRouter(prefix="/identity", tags=["unified-identity"])


@router.get("/profiles/{unified_user_id}", response_model=UnifiedUserProfileResponse)
async def get_unified_profile(
    unified_user_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    u = await get_profile(session, unified_user_id)
    if not u:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")
    return u


@router.get("/profiles/{unified_user_id}/identities", response_model=list[UserIdentityResponse])
async def get_unified_identities(
    unified_user_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    rows = await list_identities(session, unified_user_id)
    return rows


@router.post("/merge", status_code=status.HTTP_200_OK)
async def merge_identities(
    body: MergeIdentitiesRequest,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    try:
        winner = await merge_unified_users(
            session,
            winner_id=body.winner_unified_user_id,
            loser_id=body.loser_unified_user_id,
            merged_by_user_id=current_user.id,
            reason=body.reason,
        )
        await refresh_segments_for_user(session, winner.id)
        await audit_service.write_audit_log(
            session,
            action="unified_identity_merge",
            resource_type="unified_user",
            resource_id=str(winner.id),
            user_id=current_user.id,
            details={
                "loser": str(body.loser_unified_user_id),
                "winner": str(body.winner_unified_user_id),
            },
        )
        await session.commit()
        await session.refresh(winner)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"winner_unified_user_id": winner.id, "status": "merged"}


@router.get("/segments", response_model=SegmentListResponse)
async def list_segments(
    segment_key: str | None = Query(None),
    acquisition_source: str | None = Query(None),
    niche_id: uuid.UUID | None = Query(None),
    funnel_id: uuid.UUID | None = Query(None),
    min_revenue: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    from decimal import Decimal

    mr = Decimal(min_revenue) if min_revenue is not None else None
    rows, total = await query_segment_members(
        session,
        segment_key=segment_key,
        acquisition_source=acquisition_source,
        niche_id=niche_id,
        funnel_id=funnel_id,
        min_revenue=mr,
        limit=limit,
        offset=offset,
    )
    items = [SegmentMemberResponse.model_validate(r) for r in rows]
    return SegmentListResponse(items=items, total=total)


@router.patch("/profiles/{unified_user_id}/lifecycle", response_model=UnifiedUserProfileResponse)
async def patch_lifecycle(
    unified_user_id: uuid.UUID,
    body: LifecycleUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        u = await update_lifecycle(session, unified_user_id, body.lifecycle_stage)
        await audit_service.write_audit_log(
            session,
            action="unified_identity_lifecycle",
            resource_type="unified_user",
            resource_id=str(unified_user_id),
            user_id=current_user.id,
            details={"lifecycle_stage": body.lifecycle_stage},
        )
        await session.commit()
        await session.refresh(u)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    return u


@router.get("/ltv/{unified_user_id}", response_model=LTVMetricsResponse)
async def get_unified_ltv(
    unified_user_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    try:
        data = await compute_ltv_metrics(session, unified_user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    return LTVMetricsResponse(**data)


@router.post("/events", status_code=status.HTTP_201_CREATED)
async def post_event(
    body: IngestEventRequest,
    session: AsyncSession = Depends(get_db),
):
    """Public event ingestion (tracking pixel / SDK)."""
    try:
        id_pairs = [(i.identity_type, i.identity_value) for i in body.identities]
        ev = await ingest_event(
            session,
            unified_user_id=body.unified_user_id,
            identities=id_pairs,
            event_type=body.event_type,
            occurred_at=body.occurred_at,
            session_id=body.session_id,
            channel=body.channel,
            payload=body.payload,
        )
        await refresh_segments_for_user(session, ev.unified_user_id)
        await session.commit()
        await session.refresh(ev)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"id": str(ev.id), "unified_user_id": str(ev.unified_user_id)}


@router.post("/revenue", status_code=status.HTTP_201_CREATED)
async def post_user_revenue(
    body: RecordUserRevenueRequest,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        row = await record_user_revenue(
            session,
            unified_user_id=body.unified_user_id,
            amount=body.amount,
            currency=body.currency,
            revenue_kind=body.revenue_kind,
            offer_id=body.offer_id,
            niche_id=body.niche_id,
            offer_type=body.offer_type,
            revenue_event_id=body.revenue_event_id,
            extra_data=body.extra_data,
        )
        await refresh_segments_for_user(session, body.unified_user_id)
        await session.commit()
        await session.refresh(row)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"id": str(row.id), "unified_user_id": str(row.unified_user_id)}


@router.post("/profiles/{unified_user_id}/segments/refresh", status_code=status.HTTP_200_OK)
async def refresh_user_segments(
    unified_user_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    await refresh_segments_for_user(session, unified_user_id)
    await session.commit()
    return {"status": "ok", "unified_user_id": str(unified_user_id)}


@router.get("/admin/profiles/{unified_user_id}/timeline", response_model=TimelineResponse)
async def admin_timeline(
    unified_user_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    events = await list_timeline_events(session, unified_user_id)
    rev_rows = await list_user_revenue_rows(session, unified_user_id)
    revenue = [
        {
            "id": str(r.id),
            "amount": str(r.amount),
            "currency": r.currency,
            "kind": r.revenue_kind,
            "recorded_at": r.recorded_at.isoformat(),
            "offer_id": str(r.offer_id) if r.offer_id else None,
        }
        for r in rev_rows
    ]
    return TimelineResponse(
        unified_user_id=unified_user_id,
        events=[UserEventResponse.model_validate(e) for e in events],
        revenue=revenue,
    )


@router.get("/admin/profiles/{unified_user_id}/attribution", response_model=AttributionChainResponse)
async def admin_attribution(
    unified_user_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    u = await get_profile(session, unified_user_id)
    if not u:
        raise HTTPException(status_code=404, detail="Profile not found")
    chain: list[AttributionStep] = []
    if u.acquisition_source:
        chain.append(
            AttributionStep(
                step="acquisition_source",
                detail={"source": u.acquisition_source, "path": u.acquisition_path},
            )
        )
    if u.trend_source_id:
        chain.append(
            AttributionStep(
                step="trend",
                detail={"trend_source_id": str(u.trend_source_id)},
            )
        )
    if u.content_post_id:
        chain.append(
            AttributionStep(
                step="content",
                detail={"post_id": str(u.content_post_id)},
            )
        )
    if u.funnel_id:
        chain.append(
            AttributionStep(
                step="funnel",
                detail={"funnel_id": str(u.funnel_id)},
            )
        )
    if u.niche_id:
        chain.append(
            AttributionStep(
                step="niche",
                detail={"niche_id": str(u.niche_id)},
            )
        )
    if u.subscriber_id:
        chain.append(
            AttributionStep(
                step="lead_subscriber",
                detail={"subscriber_id": str(u.subscriber_id)},
            )
        )
    return AttributionChainResponse(unified_user_id=unified_user_id, chain=chain)

"""Human approval queue: create, list, approve, reject, cancel."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db, require_role
from app.models.approval_request import ApprovalRequest
from app.models.user import User
from app.schemas.approval import (
    ApprovalRequestCreate,
    ApprovalRequestListResponse,
    ApprovalRequestResponse,
    ReviewBody,
)
from app.services import approval_request_service as svc

router = APIRouter(prefix="/approval-requests", tags=["approval-requests"])

_STATUSES = frozenset({"pending", "approved", "rejected", "cancelled"})


def _to_response(row: ApprovalRequest) -> ApprovalRequestResponse:
    return ApprovalRequestResponse(
        id=row.id,
        kind=row.kind,
        title=row.title,
        payload=row.payload or {},
        status=row.status,
        requested_by_user_id=row.requested_by_user_id,
        requested_by_email=row.requested_by.email if row.requested_by else None,
        decided_by_user_id=row.decided_by_user_id,
        decided_by_email=row.decided_by.email if row.decided_by else None,
        decided_at=row.decided_at,
        reviewer_comment=row.reviewer_comment,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.post("", response_model=ApprovalRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_approval_request(
    body: ApprovalRequestCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row = await svc.create_request(
        session,
        user=current_user,
        kind=body.kind,
        title=body.title,
        payload=body.payload,
    )
    await session.commit()
    loaded = await svc.get_by_id(session, row.id, current_user)
    if loaded is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to load created request",
        )
    return _to_response(loaded)


@router.get("", response_model=ApprovalRequestListResponse)
async def list_approval_requests(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    kind: str | None = None,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if status_filter and status_filter not in _STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid status filter",
        )
    rows, total = await svc.count_and_list(
        session,
        current=current_user,
        status=status_filter,
        kind=kind,
        page=page,
        per_page=per_page,
    )
    return ApprovalRequestListResponse(
        items=[_to_response(r) for r in rows],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/{request_id}", response_model=ApprovalRequestResponse)
async def get_approval_request(
    request_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row = await svc.get_by_id(session, request_id, current_user)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return _to_response(row)


@router.post("/{request_id}/approve", response_model=ApprovalRequestResponse)
async def approve_request(
    request_id: uuid.UUID,
    body: ReviewBody,
    session: AsyncSession = Depends(get_db),
    approver: User = Depends(require_role("admin", "owner")),
):
    row = await svc.approve(session, request_id, approver, body.comment)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Request not found or not pending",
        )
    await session.commit()
    loaded = await svc.get_by_id(session, request_id, approver)
    if loaded is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to load request",
        )
    return _to_response(loaded)


@router.post("/{request_id}/reject", response_model=ApprovalRequestResponse)
async def reject_request(
    request_id: uuid.UUID,
    body: ReviewBody,
    session: AsyncSession = Depends(get_db),
    approver: User = Depends(require_role("admin", "owner")),
):
    row = await svc.reject(session, request_id, approver, body.comment)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Request not found or not pending",
        )
    await session.commit()
    loaded = await svc.get_by_id(session, request_id, approver)
    if loaded is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to load request",
        )
    return _to_response(loaded)


@router.post("/{request_id}/cancel", response_model=ApprovalRequestResponse)
async def cancel_request(
    request_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row = await svc.cancel(session, request_id, current_user)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not found, not yours, or not pending",
        )
    await session.commit()
    loaded = await svc.get_by_id(session, request_id, current_user)
    if loaded is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to load request",
        )
    return _to_response(loaded)

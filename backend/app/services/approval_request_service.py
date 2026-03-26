"""Business logic for approval_requests."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.approval_request import ApprovalRequest
from app.models.audit_log import AuditLog
from app.models.enums import ApprovalRequestStatus
from app.models.user import User


def is_approver(user: User) -> bool:
    return user.role.name in ("admin", "owner")


def _list_filters(current: User, status: str | None, kind: str | None):
    q = select(ApprovalRequest)
    if not is_approver(current):
        q = q.where(ApprovalRequest.requested_by_user_id == current.id)
    if status:
        q = q.where(ApprovalRequest.status == status)
    if kind:
        q = q.where(ApprovalRequest.kind == kind)
    return q


async def create_request(
    session: AsyncSession,
    *,
    user: User,
    kind: str,
    title: str,
    payload: dict,
) -> ApprovalRequest:
    row = ApprovalRequest(
        kind=kind,
        title=title.strip(),
        payload=payload or {},
        status=ApprovalRequestStatus.PENDING.value,
        requested_by_user_id=user.id,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    session.add(
        AuditLog(
            user_id=user.id,
            action="approval_request.create",
            resource_type="approval_request",
            resource_id=str(row.id),
            details={"kind": kind, "title": title},
        )
    )
    return row


async def count_and_list(
    session: AsyncSession,
    *,
    current: User,
    status: str | None,
    kind: str | None,
    page: int,
    per_page: int,
) -> tuple[list[ApprovalRequest], int]:
    base = _list_filters(current, status, kind)
    count_stmt = select(func.count()).select_from(base.subquery())
    total = (await session.execute(count_stmt)).scalar() or 0

    stmt = (
        base.options(
            selectinload(ApprovalRequest.requested_by),
            selectinload(ApprovalRequest.decided_by),
        )
        .order_by(ApprovalRequest.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await session.execute(stmt)
    rows = list(result.scalars().all())
    return rows, int(total)


async def get_by_id(
    session: AsyncSession,
    request_id: uuid.UUID,
    current: User,
) -> ApprovalRequest | None:
    stmt = (
        select(ApprovalRequest)
        .where(ApprovalRequest.id == request_id)
        .options(
            selectinload(ApprovalRequest.requested_by),
            selectinload(ApprovalRequest.decided_by),
        )
    )
    result = await session.execute(stmt)
    row = result.scalar_one_or_none()
    if row is None:
        return None
    if not is_approver(current) and row.requested_by_user_id != current.id:
        return None
    return row


async def approve(
    session: AsyncSession,
    request_id: uuid.UUID,
    approver: User,
    comment: str | None,
) -> ApprovalRequest | None:
    row = await session.get(ApprovalRequest, request_id)
    if row is None or row.status != ApprovalRequestStatus.PENDING.value:
        return None
    row.status = ApprovalRequestStatus.APPROVED.value
    row.decided_by_user_id = approver.id
    row.decided_at = datetime.now(timezone.utc)
    row.reviewer_comment = (comment or "").strip() or None
    session.add(
        AuditLog(
            user_id=approver.id,
            action="approval_request.approve",
            resource_type="approval_request",
            resource_id=str(row.id),
            details={"kind": row.kind, "comment": row.reviewer_comment},
        )
    )
    return row


async def reject(
    session: AsyncSession,
    request_id: uuid.UUID,
    approver: User,
    comment: str | None,
) -> ApprovalRequest | None:
    row = await session.get(ApprovalRequest, request_id)
    if row is None or row.status != ApprovalRequestStatus.PENDING.value:
        return None
    row.status = ApprovalRequestStatus.REJECTED.value
    row.decided_by_user_id = approver.id
    row.decided_at = datetime.now(timezone.utc)
    row.reviewer_comment = (comment or "").strip() or None
    session.add(
        AuditLog(
            user_id=approver.id,
            action="approval_request.reject",
            resource_type="approval_request",
            resource_id=str(row.id),
            details={"kind": row.kind, "comment": row.reviewer_comment},
        )
    )
    return row


async def cancel(
    session: AsyncSession,
    request_id: uuid.UUID,
    user: User,
) -> ApprovalRequest | None:
    row = await session.get(ApprovalRequest, request_id)
    if row is None:
        return None
    if row.requested_by_user_id != user.id:
        return None
    if row.status != ApprovalRequestStatus.PENDING.value:
        return None
    row.status = ApprovalRequestStatus.CANCELLED.value
    row.decided_at = datetime.now(timezone.utc)
    session.add(
        AuditLog(
            user_id=user.id,
            action="approval_request.cancel",
            resource_type="approval_request",
            resource_id=str(row.id),
            details={"kind": row.kind},
        )
    )
    return row

"""Identity resolution, profile materialization, merge, and event ingestion."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Iterable

import structlog
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.revenue_event import RevenueEvent
from app.models.unified_identity import (
    IdentityMergeLog,
    UnifiedUser,
    UserEvent,
    UserIdentity,
    UserRevenue,
    UserSegment,
)

logger = structlog.get_logger()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(value: str) -> str:
    return value.strip().lower()


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    return digits or value.strip()


def normalize_identity(identity_type: str, value: str) -> str:
    t = identity_type.lower().strip()
    v = value.strip()
    if t == "email":
        return normalize_email(v)
    if t == "phone":
        return normalize_phone(v)
    return v.lower() if t in ("cookie", "session") else v


async def get_identity_user(
    session: AsyncSession, identity_type: str, identity_value: str
) -> UnifiedUser | None:
    norm = normalize_identity(identity_type, identity_value)
    stmt = (
        select(UnifiedUser)
        .join(UserIdentity, UserIdentity.unified_user_id == UnifiedUser.id)
        .where(
            UserIdentity.identity_type == identity_type.lower().strip(),
            UserIdentity.identity_value == norm,
        )
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def ensure_identity_row(
    session: AsyncSession,
    unified_user: UnifiedUser,
    identity_type: str,
    identity_value: str,
    *,
    verified: bool = False,
) -> UserIdentity:
    it = identity_type.lower().strip()
    iv = normalize_identity(it, identity_value)
    existing = (
        await session.execute(
            select(UserIdentity).where(
                UserIdentity.identity_type == it,
                UserIdentity.identity_value == iv,
            )
        )
    ).scalar_one_or_none()
    if existing:
        if existing.unified_user_id != unified_user.id:
            raise ValueError("identity_already_bound_to_another_user")
        return existing
    row = UserIdentity(
        id=uuid.uuid4(),
        unified_user_id=unified_user.id,
        identity_type=it,
        identity_value=iv,
        is_verified=verified,
        verified_at=datetime.now(timezone.utc) if verified else None,
    )
    session.add(row)
    return row


async def create_unified_user(
    session: AsyncSession,
    *,
    primary_email: str | None = None,
    primary_phone: str | None = None,
    acquisition_source: str | None = None,
    acquisition_path: str | None = None,
    niche_id: uuid.UUID | None = None,
    extra_data: dict[str, Any] | None = None,
) -> UnifiedUser:
    now = datetime.now(timezone.utc)
    u = UnifiedUser(
        id=uuid.uuid4(),
        primary_email=normalize_email(primary_email) if primary_email else None,
        primary_phone=normalize_phone(primary_phone) if primary_phone else None,
        acquisition_source=acquisition_source,
        acquisition_path=acquisition_path,
        niche_id=niche_id,
        last_activity_at=now,
        extra_data=extra_data or {},
    )
    session.add(u)
    await session.flush()
    return u


async def resolve_or_create_from_identities(
    session: AsyncSession,
    identities: Iterable[tuple[str, str]],
    *,
    acquisition_source: str | None = None,
    acquisition_path: str | None = None,
    niche_id: uuid.UUID | None = None,
) -> UnifiedUser:
    found: UnifiedUser | None = None
    for itype, ival in identities:
        if not ival:
            continue
        u = await get_identity_user(session, itype, ival)
        if u:
            found = u
            break
    if found is None:
        pe = None
        pp = None
        for itype, ival in identities:
            if itype.lower() == "email" and ival:
                pe = ival
            if itype.lower() == "phone" and ival:
                pp = ival
        found = await create_unified_user(
            session,
            primary_email=pe,
            primary_phone=pp,
            acquisition_source=acquisition_source,
            acquisition_path=acquisition_path,
            niche_id=niche_id,
        )
    for itype, ival in identities:
        if not ival:
            continue
        await ensure_identity_row(session, found, itype, ival)
    await session.flush()
    return found


async def touch_activity(session: AsyncSession, unified_user: UnifiedUser) -> None:
    unified_user.last_activity_at = datetime.now(timezone.utc)
    await session.flush()


async def ingest_event(
    session: AsyncSession,
    *,
    unified_user_id: uuid.UUID | None,
    identities: list[tuple[str, str]],
    event_type: str,
    occurred_at: datetime | None,
    session_id: str | None,
    channel: str | None,
    payload: dict[str, Any],
) -> UserEvent:
    if unified_user_id:
        u = await session.get(UnifiedUser, unified_user_id)
        if not u:
            raise ValueError("unified_user_not_found")
    else:
        if not identities:
            raise ValueError("identities_or_unified_user_id_required")
        u = await resolve_or_create_from_identities(session, identities)

    now = occurred_at or datetime.now(timezone.utc)
    ev = UserEvent(
        id=uuid.uuid4(),
        unified_user_id=u.id,
        event_type=event_type,
        occurred_at=now,
        session_id=session_id,
        channel=channel,
        payload=payload,
    )
    session.add(ev)

    if event_type == "page_view":
        u.page_views = int(u.page_views or 0) + 1
    if event_type in ("session_start", "funnel_entry") or payload.get("new_session"):
        u.sessions_count = int(u.sessions_count or 0) + 1
    u.last_activity_at = now
    u.engagement_score = Decimal(str(float(u.engagement_score or 0) + 0.25))

    await session.flush()
    return ev


async def record_user_revenue(
    session: AsyncSession,
    *,
    unified_user_id: uuid.UUID,
    amount: Decimal,
    currency: str,
    revenue_kind: str,
    offer_id: uuid.UUID | None,
    niche_id: uuid.UUID | None,
    offer_type: str | None,
    revenue_event_id: uuid.UUID | None,
    extra_data: dict[str, Any] | None,
    recorded_at: datetime | None = None,
) -> UserRevenue:
    u = await session.get(UnifiedUser, unified_user_id)
    if not u:
        raise ValueError("unified_user_not_found")

    signed = amount if revenue_kind != "refund" else -abs(amount)
    row = UserRevenue(
        id=uuid.uuid4(),
        unified_user_id=u.id,
        revenue_event_id=revenue_event_id,
        offer_id=offer_id,
        niche_id=niche_id,
        offer_type=offer_type,
        amount=signed,
        currency=currency,
        revenue_kind=revenue_kind,
        recorded_at=recorded_at or datetime.now(timezone.utc),
        extra_data=extra_data,
    )
    session.add(row)

    u.total_revenue = Decimal(u.total_revenue or 0) + signed
    if revenue_kind in ("purchase", "subscription"):
        u.order_count = int(u.order_count or 0) + 1
        if u.first_conversion_at is None:
            u.first_conversion_at = row.recorded_at
    if u.order_count and u.order_count > 0:
        u.avg_order_value = u.total_revenue / Decimal(u.order_count)
    u.last_activity_at = row.recorded_at

    await session.flush()
    return row


async def merge_unified_users(
    session: AsyncSession,
    *,
    winner_id: uuid.UUID,
    loser_id: uuid.UUID,
    merged_by_user_id: uuid.UUID | None,
    reason: str | None,
) -> UnifiedUser:
    if winner_id == loser_id:
        raise ValueError("cannot_merge_same_user")

    winner = await session.get(UnifiedUser, winner_id)
    loser = await session.get(UnifiedUser, loser_id)
    if not winner or not loser:
        raise ValueError("user_not_found")

    await session.execute(
        update(UserEvent).where(UserEvent.unified_user_id == loser_id).values(unified_user_id=winner_id)
    )
    await session.execute(
        update(UserRevenue).where(UserRevenue.unified_user_id == loser_id).values(unified_user_id=winner_id)
    )
    await session.execute(
        update(RevenueEvent).where(RevenueEvent.unified_user_id == loser_id).values(unified_user_id=winner_id)
    )
    await session.execute(delete(UserSegment).where(UserSegment.unified_user_id == loser_id))

    loser_idents = (
        await session.execute(select(UserIdentity).where(UserIdentity.unified_user_id == loser_id))
    ).scalars().all()

    for ident in loser_idents:
        existing_winner = (
            await session.execute(
                select(UserIdentity).where(
                    UserIdentity.identity_type == ident.identity_type,
                    UserIdentity.identity_value == ident.identity_value,
                    UserIdentity.unified_user_id == winner_id,
                )
            )
        ).scalar_one_or_none()
        if existing_winner:
            await session.delete(ident)
        else:
            ident.unified_user_id = winner_id

    winner.page_views = int(winner.page_views or 0) + int(loser.page_views or 0)
    winner.sessions_count = int(winner.sessions_count or 0) + int(loser.sessions_count or 0)
    winner.total_revenue = Decimal(winner.total_revenue or 0) + Decimal(loser.total_revenue or 0)
    winner.order_count = int(winner.order_count or 0) + int(loser.order_count or 0)
    if winner.order_count > 0:
        winner.avg_order_value = winner.total_revenue / Decimal(winner.order_count)

    if loser.first_seen_at and (winner.first_seen_at is None or loser.first_seen_at < winner.first_seen_at):
        winner.first_seen_at = loser.first_seen_at
    if loser.last_activity_at:
        if winner.last_activity_at is None or loser.last_activity_at > winner.last_activity_at:
            winner.last_activity_at = loser.last_activity_at
    if loser.first_conversion_at:
        if winner.first_conversion_at is None or loser.first_conversion_at > loser.first_conversion_at:
            winner.first_conversion_at = loser.first_conversion_at

    for field in ("primary_email", "primary_phone", "subscriber_id", "niche_id"):
        lv = getattr(loser, field)
        wv = getattr(winner, field)
        if wv is None and lv is not None:
            setattr(winner, field, lv)

    winner.lead_score = Decimal(
        str(max(float(winner.lead_score or 0), float(loser.lead_score or 0)))
    )
    winner.engagement_score = Decimal(
        str(max(float(winner.engagement_score or 0), float(loser.engagement_score or 0)))
    )

    log = IdentityMergeLog(
        id=uuid.uuid4(),
        winner_unified_user_id=winner_id,
        loser_unified_user_id=loser_id,
        reason=reason,
        merged_by_user_id=merged_by_user_id,
        merged_at=datetime.now(timezone.utc),
        details={"loser_snapshot": {"email": loser.primary_email, "phone": loser.primary_phone}},
    )
    session.add(log)

    await session.delete(loser)
    await session.flush()
    await session.refresh(winner)

    logger.info(
        "unified_identity_merged",
        winner=str(winner_id),
        loser=str(loser_id),
        reason=reason,
    )
    return winner


async def get_profile(session: AsyncSession, unified_user_id: uuid.UUID) -> UnifiedUser | None:
    return await session.get(UnifiedUser, unified_user_id)


async def list_identities(session: AsyncSession, unified_user_id: uuid.UUID) -> list[UserIdentity]:
    q = await session.execute(select(UserIdentity).where(UserIdentity.unified_user_id == unified_user_id))
    return list(q.scalars().all())


async def list_timeline_events(
    session: AsyncSession, unified_user_id: uuid.UUID, limit: int = 200
) -> list[UserEvent]:
    stmt = (
        select(UserEvent)
        .where(UserEvent.unified_user_id == unified_user_id)
        .order_by(UserEvent.occurred_at.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())


async def list_user_revenue_rows(
    session: AsyncSession, unified_user_id: uuid.UUID, limit: int = 200
) -> list[UserRevenue]:
    stmt = (
        select(UserRevenue)
        .where(UserRevenue.unified_user_id == unified_user_id)
        .order_by(UserRevenue.recorded_at.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())


async def update_lifecycle(session: AsyncSession, unified_user_id: uuid.UUID, lifecycle_stage: str) -> UnifiedUser:
    u = await session.get(UnifiedUser, unified_user_id)
    if not u:
        raise ValueError("unified_user_not_found")
    u.lifecycle_stage = lifecycle_stage
    await session.flush()
    return u


async def count_by_segment(
    session: AsyncSession, segment_key: str | None = None
) -> int:
    stmt = select(func.count()).select_from(UserSegment)
    if segment_key:
        stmt = stmt.where(UserSegment.segment_key == segment_key)
    return int((await session.execute(stmt)).scalar_one() or 0)


async def query_segment_members(
    session: AsyncSession,
    *,
    segment_key: str | None,
    acquisition_source: str | None,
    niche_id: uuid.UUID | None,
    funnel_id: uuid.UUID | None,
    min_revenue: Decimal | None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[UserSegment], int]:
    def _apply_filters(q):
        if segment_key:
            q = q.where(UserSegment.segment_key == segment_key)
        if acquisition_source:
            q = q.where(UnifiedUser.acquisition_source == acquisition_source)
        if niche_id:
            q = q.where(UnifiedUser.niche_id == niche_id)
        if funnel_id:
            q = q.where(UnifiedUser.funnel_id == funnel_id)
        if min_revenue is not None:
            q = q.where(UnifiedUser.total_revenue >= min_revenue)
        return q

    base_join = UserSegment.unified_user_id == UnifiedUser.id
    count_stmt = select(func.count()).select_from(UserSegment).join(UnifiedUser, base_join)
    count_stmt = _apply_filters(count_stmt)
    total = int((await session.execute(count_stmt)).scalar_one() or 0)

    stmt = (
        select(UserSegment)
        .join(UnifiedUser, base_join)
    )
    stmt = _apply_filters(stmt)
    stmt = stmt.order_by(UserSegment.computed_at.desc()).limit(limit).offset(offset)
    rows = list((await session.execute(stmt)).scalars().all())
    return rows, total

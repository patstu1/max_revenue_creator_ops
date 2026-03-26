"""Dynamic segment scoring and materialized membership rows."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.unified_identity import UnifiedUser, UserSegment

SEG_HIGH_INTENT = "high_intent"
SEG_HIGH_LTV = "high_ltv"
SEG_CHURN_RISK = "churn_risk"
SEG_NEW_USER = "new_user"
SEG_RETURNING = "returning_user"

HIGH_INTENT_LEAD = 50.0
HIGH_LTV_REVENUE = Decimal("500.00")
CHURN_DAYS = 30
NEW_USER_DAYS = 14


async def refresh_segments_for_user(session: AsyncSession, unified_user_id: uuid.UUID) -> list[UserSegment]:
    u = await session.get(UnifiedUser, unified_user_id)
    if not u:
        raise ValueError("unified_user_not_found")

    now = datetime.now(timezone.utc)
    await session.execute(delete(UserSegment).where(UserSegment.unified_user_id == unified_user_id))

    segments: list[tuple[str, float | None, dict]] = []

    if float(u.lead_score or 0) >= HIGH_INTENT_LEAD:
        segments.append((SEG_HIGH_INTENT, float(u.lead_score or 0), {"rule": "lead_score"}))

    if Decimal(u.total_revenue or 0) >= HIGH_LTV_REVENUE:
        segments.append((SEG_HIGH_LTV, float(u.total_revenue or 0), {"rule": "total_revenue"}))

    if u.subscription_status in ("active", "trialing") and u.last_activity_at:
        if u.last_activity_at < now - timedelta(days=CHURN_DAYS):
            segments.append((SEG_CHURN_RISK, -1.0, {"rule": "inactive_days", "days": CHURN_DAYS}))

    if u.first_seen_at and (now - u.first_seen_at).days <= NEW_USER_DAYS:
        segments.append((SEG_NEW_USER, (now - u.first_seen_at).days, {"rule": "first_seen"}))

    if int(u.sessions_count or 0) > 1 or (u.page_views or 0) > 3:
        segments.append((SEG_RETURNING, float(u.sessions_count or 0), {"rule": "sessions_or_views"}))

    out: list[UserSegment] = []
    for key, score, meta in segments:
        row = UserSegment(
            id=uuid.uuid4(),
            unified_user_id=unified_user_id,
            segment_key=key,
            score=score,
            computed_at=now,
            segment_meta=meta,
        )
        session.add(row)
        out.append(row)
    await session.flush()
    return out


async def refresh_all_users(session: AsyncSession, limit: int = 5000) -> int:
    """Batch refresh (for cron/worker). Returns rows processed."""
    q = await session.execute(select(UnifiedUser.id).order_by(UnifiedUser.updated_at.desc()).limit(limit))
    ids = [r[0] for r in q.all()]
    for uid in ids:
        await refresh_segments_for_user(session, uid)
    return len(ids)

"""
Central revenue loop: snapshot signals → audit trail → optional downstream hooks.

This ties together *measurement* (what happened) without mutating offers or posts here;
workers and other tasks remain the execution layer.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.revenue_event import RevenueEvent
from app.models.trend_item import TrendItem
from app.services.audit_service import write_audit_log
from app.services.feature_flags import get_flag

logger = structlog.get_logger()


async def run_revenue_cycle(session: AsyncSession) -> dict:
    """
    Periodic snapshot of revenue-adjacent signals + structured audit log.

    Gated by feature flag `revenue_orchestrator` (default True once initialized).
    """
    enabled = await get_flag(session, "revenue_orchestrator")
    if not enabled:
        return {"skipped": True, "reason": "revenue_orchestrator flag disabled"}

    now = datetime.now(timezone.utc)
    d7 = now - timedelta(days=7)
    d24 = now - timedelta(hours=24)

    rev_7d = await session.scalar(
        select(func.coalesce(func.sum(RevenueEvent.amount), 0)).where(RevenueEvent.recorded_at >= d7)
    )
    trends_24h = await session.scalar(
        select(func.count(TrendItem.id)).where(TrendItem.discovered_at >= d24)
    )
    active_accounts = await session.scalar(
        select(func.count(Account.id)).where(Account.is_active.is_(True))
    )

    snapshot = {
        "window_days": 7,
        "revenue_sum_7d": float(rev_7d or 0),
        "trend_items_24h": int(trends_24h or 0),
        "active_accounts": int(active_accounts or 0),
        "ts": now.isoformat(),
    }

    await write_audit_log(
        session,
        action="revenue_orchestrator_cycle",
        resource_type="system",
        resource_id="revenue_cycle",
        user_id=None,
        details=snapshot,
    )

    logger.info("revenue_orchestrator_cycle", **snapshot)
    return {"ok": True, "snapshot": snapshot}

"""
Unified intelligent operations cycle: policy → observe → chain existing engines.

This does not replace individual Celery schedules; it coordinates a configurable
subset in one audit-friendly pass. Extend `chain` in the master policy over time.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models.account import Account
from app.services.audit_service import write_audit_log
from app.services.automation_policy_service import get_master_policy
from app.services.distribution import auto_assign_content_to_queues
from app.services.feature_flags import get_all_flags, get_flag
from app.services.revenue_command_service import get_revenue_overview
from app.services.revenue_orchestrator import run_revenue_cycle
from app.services.trend_ingestion import ingest_all_active_sources

logger = structlog.get_logger()


async def _account_stage_counts(session: AsyncSession) -> dict[str, int]:
    rows = (await session.execute(select(Account.stage, func.count(Account.id)).group_by(Account.stage))).all()
    return {str(row[0]): int(row[1]) for row in rows}


async def _gather_snapshot(session: AsyncSession) -> dict:
    overview = await get_revenue_overview(session)
    stages = await _account_stage_counts(session)
    return {
        "inventory": overview.get("inventory"),
        "owned_distribution": overview.get("owned_distribution"),
        "ltv": overview.get("ltv"),
        "feature_flags": overview.get("feature_flags"),
        "accounts_by_stage": stages,
        "ts": datetime.now(timezone.utc).isoformat(),
    }


async def run_intelligent_ops_cycle() -> dict:
    """Run one master cycle (call from Celery). Uses separate sessions per sub-engine."""
    result: dict = {
        "ok": True,
        "steps": [],
        "snapshot": None,
        "policy": None,
        "mode": "full",
    }

    async with AsyncSessionLocal() as session:
        if not await get_flag(session, "intelligent_ops"):
            logger.info("intelligent_ops_skipped", reason="feature flag disabled")
            return {"ok": False, "skipped": True, "reason": "intelligent_ops flag disabled"}

        policy = await get_master_policy(session)
        result["policy"] = {
            "enabled": policy.get("enabled"),
            "safe_mode": policy.get("safe_mode"),
            "chain": policy.get("chain"),
        }

        if not policy.get("enabled", True):
            return {"ok": False, "skipped": True, "reason": "master policy disabled"}

        snapshot = await _gather_snapshot(session)
        result["snapshot"] = snapshot

        if policy.get("safe_mode"):
            result["mode"] = "safe_only"
            await write_audit_log(
                session,
                action="intelligent_ops_cycle",
                resource_type="system",
                resource_id="intelligent_ops",
                user_id=None,
                details={**result, "note": "safe_mode: no chained mutations"},
            )
            logger.info("intelligent_ops_safe_mode_complete")
            return result

        if not policy.get("execute_pipeline", True):
            result["mode"] = "observe_only"
            await write_audit_log(
                session,
                action="intelligent_ops_cycle",
                resource_type="system",
                resource_id="intelligent_ops",
                user_id=None,
                details={**result, "note": "execute_pipeline false"},
            )
            return result

    chain = policy.get("chain") or {}

    if chain.get("revenue_snapshot", True):
        async with AsyncSessionLocal() as s:
            rev = await run_revenue_cycle(s)
            result["steps"].append({"name": "revenue_snapshot", "result": rev})

    if chain.get("distribution_auto_assign", False):
        async with AsyncSessionLocal() as s:
            if not await get_flag(s, "auto_publishing"):
                result["steps"].append({
                    "name": "distribution_auto_assign",
                    "skipped": True,
                    "reason": "auto_publishing flag disabled",
                })
            else:
                assignments = await auto_assign_content_to_queues(s)
                result["steps"].append({
                    "name": "distribution_auto_assign",
                    "result": {"assigned_count": len(assignments)},
                })

    if chain.get("trend_ingestion", False):
        async with AsyncSessionLocal() as s:
            if not await get_flag(s, "trend_ingestion"):
                result["steps"].append({
                    "name": "trend_ingestion",
                    "skipped": True,
                    "reason": "trend_ingestion flag disabled",
                })
            else:
                ing = await ingest_all_active_sources(s)
                result["steps"].append({"name": "trend_ingestion", "result": ing})

    async with AsyncSessionLocal() as session:
        flags = await get_all_flags(session)
        result["flags_at_end"] = {"total": len(flags), "enabled": sum(1 for f in flags if f.get("enabled"))}
        await write_audit_log(
            session,
            action="intelligent_ops_cycle",
            resource_type="system",
            resource_id="intelligent_ops",
            user_id=None,
            details=result,
        )

    logger.info("intelligent_ops_cycle_complete", steps=len(result["steps"]))
    return result

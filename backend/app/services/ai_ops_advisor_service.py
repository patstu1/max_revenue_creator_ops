"""
AI Ops Advisor: metrics + rule-based alerts + optional LLM narrative + stored digest.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import structlog
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.audit_log import AuditLog
from app.services.account_lifecycle import demand_forecast
from app.services.feature_flags import get_all_flags
from app.services.revenue_command_service import get_revenue_overview
from app.services.settings_service import get_raw_value, upsert_setting
from app.redis_client import redis_client
from app.metrics_business import OPS_LLM_CACHE_HITS, OPS_LLM_CACHE_MISSES

logger = structlog.get_logger()

DIGEST_SETTING_KEY = "ops.advisor.last_digest"


async def _check_postgres(session: AsyncSession) -> bool:
    try:
        await session.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.warning("ops_advisor_db_check_failed", error=str(e))
        return False


async def _check_redis() -> bool:
    try:
        await redis_client.ping()
        return True
    except Exception as e:
        logger.warning("ops_advisor_redis_check_failed", error=str(e))
        return False


async def _recent_audit_stats(session: AsyncSession, hours: int = 24) -> dict[str, Any]:
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    total = await session.scalar(
        select(func.count(AuditLog.id)).where(AuditLog.created_at >= since)
    )
    orch = await session.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.created_at >= since,
            AuditLog.action == "revenue_orchestrator_cycle",
        )
    )
    intel = await session.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.created_at >= since,
            AuditLog.action == "intelligent_ops_cycle",
        )
    )
    return {
        "audit_events_24h": int(total or 0),
        "revenue_orchestrator_cycles_24h": int(orch or 0),
        "intelligent_ops_cycles_24h": int(intel or 0),
    }


async def gather_ops_metrics(session: AsyncSession) -> dict[str, Any]:
    overview = await get_revenue_overview(session)
    try:
        forecast = await demand_forecast(session)
    except Exception as e:
        logger.warning("ops_advisor_forecast_failed", error=str(e))
        forecast = []

    flags = await get_all_flags(session)
    enabled = sum(1 for f in flags if f.get("enabled"))

    inv = overview.get("inventory") or {}
    postgres_ok = await _check_postgres(session)
    redis_ok = await _check_redis()
    audit = await _recent_audit_stats(session)

    scale_summary: dict[str, Any] | None = None
    try:
        from app.services.revenue_scale_engine import compute_revenue_scale_intelligence

        full_scale = await compute_revenue_scale_intelligence(session)
        scale_summary = {
            "portfolio": full_scale.get("portfolio"),
            "top_segments": (full_scale.get("segments_ranked") or [])[:5],
            "primary": (full_scale.get("executive_summary") or {}).get("primary_opportunity"),
            "diversification_warning": (full_scale.get("executive_summary") or {}).get(
                "diversification_warning"
            ),
            "hypothetical_budget_top": (full_scale.get("hypothetical_budget_allocation") or {}).get(
                "segments", []
            )[:4],
        }
    except Exception as e:
        logger.warning("ops_advisor_scale_engine_failed", error=str(e))

    return {
        "ts": datetime.now(timezone.utc).isoformat(),
        "connectivity": {
            "postgres": postgres_ok,
            "redis": redis_ok,
        },
        "inventory": inv,
        "owned_distribution": overview.get("owned_distribution"),
        "ltv": overview.get("ltv"),
        "feature_flags": {
            "enabled_count": enabled,
            "total": len(flags),
            "all_on": enabled >= len(flags) and len(flags) > 0,
        },
        "demand_forecast_top": forecast[:8],
        "audit": audit,
        "scale_intelligence": scale_summary,
    }


def evaluate_alert_rules(metrics: dict[str, Any]) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    conn = metrics.get("connectivity") or {}
    if not conn.get("postgres"):
        alerts.append({
            "level": "critical",
            "code": "postgres_unreachable",
            "title": "Database unreachable",
            "detail": "Health checks failed against PostgreSQL.",
        })
    if not conn.get("redis"):
        alerts.append({
            "level": "critical",
            "code": "redis_unreachable",
            "title": "Redis unreachable",
            "detail": "Celery broker / cache may be impaired.",
        })

    inv = metrics.get("inventory") or {}
    products = int(inv.get("products") or 0)
    funnels = int(inv.get("funnels") or 0)
    offers = int(inv.get("offers") or 0)
    if products + funnels + offers == 0:
        alerts.append({
            "level": "info",
            "code": "empty_revenue_inventory",
            "title": "Revenue inventory empty",
            "detail": "No products, funnels, or offers yet — seed or create playbook content.",
        })

    ff = metrics.get("feature_flags") or {}
    if ff.get("total") and ff.get("enabled_count", 0) < ff["total"] * 0.4:
        alerts.append({
            "level": "warning",
            "code": "flags_partially_disabled",
            "title": "Many feature flags off",
            "detail": f"Only {ff.get('enabled_count')}/{ff.get('total')} flags enabled.",
        })

    audit = metrics.get("audit") or {}
    if (
        audit.get("intelligent_ops_cycles_24h", 0) == 0
        and int(audit.get("audit_events_24h") or 0) > 8
    ):
        alerts.append({
            "level": "info",
            "code": "no_intelligent_ops_recently",
            "title": "No intelligent ops cycles in 24h (system is active)",
            "detail": "Confirm Celery scheduler is running and intelligent_ops flag is on.",
        })

    for row in metrics.get("demand_forecast_top") or []:
        rec = int(row.get("recommended_new_accounts") or 0)
        ds = float(row.get("demand_score") or 0)
        if rec > 0 and ds >= 40:
            alerts.append({
                "level": "info",
                "code": "scale_opportunity",
                "title": f"Scale: {row.get('niche_name', 'Niche')} / {row.get('platform_name', 'Platform')}",
                "detail": (
                    f"Demand score {ds:.1f}, active accounts {row.get('active_account_count', 0)}, "
                    f"recommended +{rec} creator account(s)."
                ),
                "data": row,
            })

    si = metrics.get("scale_intelligence") or {}
    pri = si.get("primary")
    if isinstance(pri, dict) and pri.get("tier") in ("S", "A") and pri.get(
        "recommended_action"
    ) in ("aggressive_scale", "scale"):
        alerts.append({
            "level": "info",
            "code": "scale_engine_tier",
            "title": f"Scale engine: {pri.get('tier')} — {pri.get('niche_name')}/{pri.get('platform_name')}",
            "detail": (
                f"Composite {pri.get('composite_scale_score')} · "
                f"{pri.get('recommended_action')} · "
                f"suggested +{pri.get('suggested_new_accounts', {}).get('point_estimate', 0)} accounts"
            ),
        })
    if si.get("diversification_warning"):
        alerts.append({
            "level": "warning",
            "code": "revenue_concentration",
            "title": "Revenue concentration risk",
            "detail": str(si["diversification_warning"]),
        })

    return alerts


async def _llm_advisory_brief(metrics: dict[str, Any], alerts: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not settings.OPENAI_API_KEY:
        return None
    if not settings.OPS_ADVISOR_USE_LLM:
        return None

    payload = {
        "metrics": metrics,
        "alerts": [{"level": a.get("level"), "title": a.get("title"), "detail": a.get("detail")} for a in alerts],
    }
    system = (
        "You are an operations advisor for a creator revenue automation platform. "
        "Be concise, practical, and conservative. Never invent metrics — only interpret what is given. "
        "Output valid JSON only with keys: summary (string, max 120 words), "
        "needs_human_attention (boolean), priority_actions (array of max 5 short strings), "
        "scaling_advice (string, when to add creator accounts based on demand_forecast_top)."
    )
    user = json.dumps(payload, default=str)[:24000]

    cache_key = (
        "ops:llm:v1:"
        + hashlib.sha256((system + "\n" + user).encode("utf-8")).hexdigest()
    )
    ttl = int(getattr(settings, "OPS_LLM_CACHE_TTL_SECONDS", 3600) or 3600)
    try:
        cached = await redis_client.get(cache_key)
        if cached:
            OPS_LLM_CACHE_HITS.inc()
            return json.loads(cached)
    except Exception as e:
        logger.warning("ops_advisor_llm_cache_read_failed", error=str(e))

    OPS_LLM_CACHE_MISSES.inc()
    max_tokens = int(getattr(settings, "OPENAI_MAX_TOKENS", 1200) or 1200)

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.OPENAI_MODEL,
                    "temperature": 0.3,
                    "max_tokens": max_tokens,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "response_format": {"type": "json_object"},
                },
            )
            r.raise_for_status()
            data = r.json()
            content = data["choices"][0]["message"]["content"]
            out = json.loads(content)
            try:
                await redis_client.setex(cache_key, ttl, json.dumps(out, default=str))
            except Exception as e:
                logger.warning("ops_advisor_llm_cache_write_failed", error=str(e))
            return out
    except Exception as e:
        logger.error("ops_advisor_llm_failed", error=str(e))
        return {
            "error": str(e),
            "summary": "LLM advisory unavailable this run — using rule-based alerts only.",
            "needs_human_attention": True,
            "priority_actions": ["Review alerts above and provider dashboards manually."],
            "scaling_advice": "Defer scaling decisions until LLM or metrics pipeline is healthy.",
        }


async def build_ops_digest(session: AsyncSession) -> dict[str, Any]:
    metrics = await gather_ops_metrics(session)
    alerts = evaluate_alert_rules(metrics)
    llm = await _llm_advisory_brief(metrics, alerts)

    digest = {
        "version": 1,
        "generated_at": metrics["ts"],
        "metrics": metrics,
        "alerts": alerts,
        "llm": llm,
        "needs_attention": any(
            a.get("level") in ("warning", "critical") for a in alerts
        )
        or (bool(llm) and llm.get("needs_human_attention") is True),
    }

    await upsert_setting(
        session,
        key=DIGEST_SETTING_KEY,
        value=digest,
        category="ops_advisor",
        description="Last AI Ops Advisor digest (JSON)",
        is_secret=False,
    )
    return digest


async def get_last_digest(session: AsyncSession) -> dict[str, Any] | None:
    raw = await get_raw_value(session, DIGEST_SETTING_KEY)
    return raw if isinstance(raw, dict) else None

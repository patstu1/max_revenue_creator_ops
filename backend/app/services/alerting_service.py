"""PagerDuty Events API v2, Opsgenie, and optional generic webhook for incident alerts."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import structlog

from app.config import settings
from app.metrics_business import INCIDENT_ALERTS

logger = structlog.get_logger()

PAGERDUTY_EVENTS_URL = "https://events.pagerduty.com/v2/enqueue"


def _pd_severity_and_og_priority(severity: str) -> tuple[str, str]:
    s = (severity or "error").lower()
    if s in ("critical", "fatal"):
        return "critical", "P1"
    if s in ("warning", "warn"):
        return "warning", "P3"
    if s in ("info", "informational"):
        return "info", "P4"
    return "error", "P2"


async def _post_json(url: str, headers: dict[str, str], payload: dict[str, Any]) -> None:
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
        r = await client.post(url, json=payload, headers=headers)
        r.raise_for_status()


async def _send_pagerduty(
    *,
    title: str,
    detail: str,
    severity: str,
    source: str,
    dedup_key: str | None,
    extra: dict[str, Any] | None,
) -> str:
    key = (settings.PAGERDUTY_ROUTING_KEY or "").strip()
    if not key:
        return "skipped"
    pd_sev, _ = _pd_severity_and_og_priority(severity)
    custom = {"detail": detail, **(extra or {})}
    body: dict[str, Any] = {
        "routing_key": key,
        "event_action": "trigger",
        "payload": {
            "summary": title[:1024],
            "source": source[:255],
            "severity": pd_sev,
            "custom_details": custom,
        },
    }
    if dedup_key:
        body["dedup_key"] = dedup_key[:255]
    try:
        await _post_json(PAGERDUTY_EVENTS_URL, {}, body)
        INCIDENT_ALERTS.labels(provider="pagerduty", result="ok").inc()
        return "ok"
    except Exception as e:
        logger.warning("pagerduty_alert_failed", error=str(e))
        INCIDENT_ALERTS.labels(provider="pagerduty", result="error").inc()
        return "error"


async def _send_opsgenie(
    *,
    title: str,
    detail: str,
    severity: str,
    source: str,
    extra: dict[str, Any] | None,
) -> str:
    api_key = (settings.OPSGENIE_API_KEY or "").strip()
    if not api_key:
        return "skipped"
    _, priority = _pd_severity_and_og_priority(severity)
    url = (settings.OPSGENIE_API_URL or "https://api.opsgenie.com/v2/alerts").strip()
    desc_parts = [detail, "", f"source: {source}"]
    if extra:
        desc_parts.append(str(extra))
    payload = {
        "message": title[:13000],
        "description": "\n".join(desc_parts)[:15000],
        "priority": priority,
        "tags": ["creator-ops", "api"],
    }
    headers = {"Authorization": f"GenieKey {api_key}", "Content-Type": "application/json"}
    try:
        await _post_json(url, headers, payload)
        INCIDENT_ALERTS.labels(provider="opsgenie", result="ok").inc()
        return "ok"
    except Exception as e:
        logger.warning("opsgenie_alert_failed", error=str(e))
        INCIDENT_ALERTS.labels(provider="opsgenie", result="error").inc()
        return "error"


async def _send_incident_webhook(
    *,
    title: str,
    detail: str,
    severity: str,
    source: str,
    dedup_key: str | None,
    extra: dict[str, Any] | None,
) -> str:
    wh = (settings.INCIDENT_WEBHOOK_URL or "").strip()
    if not wh:
        return "skipped"
    payload = {
        "alert_type": "incident",
        "title": title,
        "detail": detail,
        "severity": severity,
        "source": source,
        "dedup_key": dedup_key,
        "extra": extra or {},
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
            r = await client.post(wh, json=payload)
            r.raise_for_status()
        INCIDENT_ALERTS.labels(provider="webhook", result="ok").inc()
        return "ok"
    except Exception as e:
        logger.warning("incident_webhook_failed", error=str(e))
        INCIDENT_ALERTS.labels(provider="webhook", result="error").inc()
        return "error"


async def notify_incident(
    *,
    title: str,
    detail: str,
    severity: str = "error",
    source: str = "creator-ops-api",
    dedup_key: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, str]:
    """
    Notify configured incident channels in parallel (PagerDuty, Opsgenie, generic webhook).
    No-op when ALERTING_ENABLED is false or no channels are configured.
    """
    if not getattr(settings, "ALERTING_ENABLED", True):
        return {"pagerduty": "disabled", "opsgenie": "disabled", "webhook": "disabled"}

    has_pd = bool((settings.PAGERDUTY_ROUTING_KEY or "").strip())
    has_og = bool((settings.OPSGENIE_API_KEY or "").strip())
    has_wh = bool((settings.INCIDENT_WEBHOOK_URL or "").strip())
    if not has_pd and not has_og and not has_wh:
        return {"pagerduty": "skipped", "opsgenie": "skipped", "webhook": "skipped"}

    results = await asyncio.gather(
        _send_pagerduty(
            title=title,
            detail=detail,
            severity=severity,
            source=source,
            dedup_key=dedup_key,
            extra=extra,
        ),
        _send_opsgenie(
            title=title,
            detail=detail,
            severity=severity,
            source=source,
            extra=extra,
        ),
        _send_incident_webhook(
            title=title,
            detail=detail,
            severity=severity,
            source=source,
            dedup_key=dedup_key,
            extra=extra,
        ),
    )
    return {
        "pagerduty": results[0],
        "opsgenie": results[1],
        "webhook": results[2],
    }

"""Send Ops Advisor digests via email (Resend/SendGrid) and generic webhook (e.g. Slack)."""

from __future__ import annotations

from html import escape

import httpx
import structlog

from app.config import settings
from app.services.email_provider import send_email

logger = structlog.get_logger()


def _digest_to_html(digest: dict) -> str:
    alerts = digest.get("alerts") or []
    llm = digest.get("llm") or {}
    metrics = digest.get("metrics") or {}
    conn = metrics.get("connectivity") or {}
    parts = [
        "<h2>Creator Ops — AI Advisor Digest</h2>",
        f"<p><strong>Generated:</strong> {escape(str(digest.get('generated_at', '')))}</p>",
        "<h3>Connectivity</h3><ul>",
        f"<li>PostgreSQL: {'OK' if conn.get('postgres') else 'FAIL'}</li>",
        f"<li>Redis: {'OK' if conn.get('redis') else 'FAIL'}</li>",
        "</ul>",
    ]
    if alerts:
        parts.append("<h3>Alerts</h3><ul>")
        for a in alerts:
            parts.append(
                f"<li><strong>[{escape(str(a.get('level', '')).upper())}]</strong> "
                f"{escape(str(a.get('title', '')))}: {escape(str(a.get('detail', '')))}</li>"
            )
        parts.append("</ul>")
    if isinstance(llm, dict) and llm.get("summary"):
        parts.append(f"<h3>Advisory summary</h3><p>{escape(str(llm.get('summary')))}</p>")
        pa = llm.get("priority_actions")
        if isinstance(pa, list) and pa:
            parts.append("<h4>Priority actions</h4><ul>")
            for p in pa[:8]:
                parts.append(f"<li>{escape(str(p))}</li>")
            parts.append("</ul>")
        if llm.get("scaling_advice"):
            parts.append(f"<h4>Scaling</h4><p>{escape(str(llm.get('scaling_advice')))}</p>")
    parts.append("<p style='color:#666;font-size:12px'>Automated digest — verify before acting on spend or account creation.</p>")
    return "\n".join(parts)


def _digest_to_text(digest: dict) -> str:
    lines = [
        "Creator Ops — AI Advisor Digest",
        f"Generated: {digest.get('generated_at')}",
        "",
    ]
    for a in digest.get("alerts") or []:
        lines.append(f"[{a.get('level')}] {a.get('title')}: {a.get('detail')}")
    llm = digest.get("llm") or {}
    if llm.get("summary"):
        lines.extend(["", "Summary:", str(llm.get("summary"))])
    return "\n".join(lines)


async def send_digest_notifications(digest: dict) -> dict[str, object]:
    results: dict[str, object] = {}

    mode = settings.OPS_ADVISOR_DIGEST_MODE or "all"
    alerts = digest.get("alerts") or []
    has_severe = any(a.get("level") in ("warning", "critical") for a in alerts)
    needs = bool(digest.get("needs_attention"))

    should_notify = mode == "all" or (mode == "alerts_only" and (has_severe or needs))

    to_email = settings.OPS_ADVISOR_NOTIFY_EMAIL or ""
    if to_email and should_notify:
        subj = "Creator Ops Advisor"
        if has_severe:
            subj = "[Attention] Creator Ops Advisor"
        results["email"] = await send_email(
            to_email=to_email,
            subject=subj,
            html=_digest_to_html(digest),
            text=_digest_to_text(digest),
            tags={"category": "ops_advisor"},
        )
    elif to_email:
        results["email"] = {"skipped": True, "reason": "alerts_only_mode_no_trigger"}
    else:
        results["email"] = {"skipped": True, "reason": "OPS_ADVISOR_NOTIFY_EMAIL not set"}

    webhook = settings.OPS_ALERT_WEBHOOK_URL or ""
    if webhook and should_notify:
        text = _digest_to_text(digest)[:3500]
        payload = {
            "text": f"*Creator Ops Advisor*\n```{text}```",
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                r = await client.post(webhook, json=payload)
                r.raise_for_status()
            results["webhook"] = {"ok": True}
        except Exception as e:
            logger.error("ops_webhook_failed", error=str(e))
            results["webhook"] = {"ok": False, "error": str(e)}
    elif webhook:
        results["webhook"] = {"skipped": True, "reason": "alerts_only_mode_no_trigger"}
    else:
        results["webhook"] = {"skipped": True, "reason": "no_webhook_url"}

    return results


async def send_webhook_json(payload: dict) -> dict[str, object]:
    webhook = settings.OPS_ALERT_WEBHOOK_URL or ""
    if not webhook:
        return {"skipped": True}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(webhook, json=payload)
            r.raise_for_status()
        return {"ok": True}
    except Exception as e:
        logger.error("ops_webhook_json_failed", error=str(e))
        return {"ok": False, "error": str(e)}

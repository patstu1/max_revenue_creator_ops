"""Transactional email via Resend (primary) or SendGrid (fallback)."""

from __future__ import annotations

from typing import Any

import httpx
import structlog

from app.config import settings

logger = structlog.get_logger()


async def send_email(
    *,
    to_email: str,
    subject: str,
    html: str,
    text: str | None = None,
    from_email: str | None = None,
    from_name: str | None = None,
    reply_to: str | None = None,
    tags: dict[str, str] | None = None,
) -> dict[str, Any]:
    from_addr = from_email or settings.EMAIL_FROM_DEFAULT
    name = from_name or settings.EMAIL_FROM_NAME
    provider = (settings.EMAIL_PROVIDER or "resend").lower()

    if provider == "sendgrid" and settings.SENDGRID_API_KEY:
        return await _send_sendgrid(
            to_email=to_email,
            subject=subject,
            html=html,
            text=text,
            from_email=from_addr,
            from_name=name,
            reply_to=reply_to,
        )

    if settings.RESEND_API_KEY:
        return await _send_resend(
            to_email=to_email,
            subject=subject,
            html=html,
            text=text,
            from_email=from_addr,
            from_name=name,
            reply_to=reply_to,
            tags=tags,
        )

    logger.warning("email_provider_no_key", to=to_email, subject=subject[:80])
    return {"id": None, "skipped": True, "reason": "no_email_provider_configured"}


async def _send_resend(
    *,
    to_email: str,
    subject: str,
    html: str,
    text: str | None,
    from_email: str,
    from_name: str,
    reply_to: str | None,
    tags: dict[str, str] | None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "from": f"{from_name} <{from_email}>",
        "to": [to_email],
        "subject": subject,
        "html": html,
    }
    if text:
        payload["text"] = text
    if reply_to:
        payload["reply_to"] = reply_to
    if tags:
        payload["tags"] = [{"name": k, "value": v} for k, v in tags.items()]

    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        r.raise_for_status()
        data = r.json()
        logger.info("resend_email_sent", to=to_email, id=data.get("id"))
        return {"id": data.get("id"), "provider": "resend", "raw": data}


async def _send_sendgrid(
    *,
    to_email: str,
    subject: str,
    html: str,
    text: str | None,
    from_email: str,
    from_name: str,
    reply_to: str | None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "personalizations": [{"to": [{"email": to_email}]}],
        "from": {"email": from_email, "name": from_name},
        "subject": subject,
        "content": [{"type": "text/html", "value": html}],
    }
    if text:
        body["content"].append({"type": "text/plain", "value": text})
    if reply_to:
        body["reply_to"] = {"email": reply_to}

    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            "https://api.sendgrid.com/v3/mail/send",
            headers={
                "Authorization": f"Bearer {settings.SENDGRID_API_KEY}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        r.raise_for_status()
        msg_id = r.headers.get("X-Message-Id")
        logger.info("sendgrid_email_sent", to=to_email, id=msg_id)
        return {"id": msg_id, "provider": "sendgrid"}

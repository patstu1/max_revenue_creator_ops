"""Generate short-form content via OpenAI for the revenue loop."""

from __future__ import annotations

import json
import uuid
from typing import Any

import httpx
import structlog
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.revenue_loop import ContentItem
from app.services import revenue_loop_attribution_service

logger = structlog.get_logger()

OPENAI_URL = "https://api.openai.com/v1/chat/completions"


def _require_openai() -> str:
    key = (settings.OPENAI_API_KEY or "").strip()
    if not key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Add it to .env for autonomous content generation."
        )
    return key


def generate_content(
    session: Session,
    *,
    platform: str,
) -> ContentItem:
    """
    Call OpenAI to produce caption + script, persist a draft ContentItem.
    """
    api_key = _require_openai()
    platform = platform.lower().strip()
    if platform not in ("instagram", "tiktok"):
        platform = "instagram"

    prompt = (
        f"You write viral short-form content for {platform}. "
        "Return ONLY valid JSON with keys: caption (string, under 2200 chars), "
        "script (string, spoken-word script under 500 words). "
        "No markdown, no extra keys."
    )

    body: dict[str, Any] = {
        "model": settings.OPENAI_MODEL,
        "max_tokens": min(settings.OPENAI_MAX_TOKENS, 2000),
        "temperature": 0.85,
        "messages": [
            {"role": "system", "content": "You output only compact JSON."},
            {"role": "user", "content": prompt},
        ],
    }

    with httpx.Client(timeout=60.0) as client:
        r = client.post(
            OPENAI_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        r.raise_for_status()
        data = r.json()

    text = (
        (data.get("choices") or [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    )
    if not text:
        raise RuntimeError("OpenAI returned empty content")

    payload = _parse_json_payload(text)
    caption = str(payload.get("caption", "")).strip()
    script = str(payload.get("script", "")).strip()
    if not caption or not script:
        raise RuntimeError("OpenAI JSON missing caption or script")

    item = ContentItem(
        id=uuid.uuid4(),
        platform=platform,
        video_url=None,
        caption=caption[:8000],
        script_text=script[:32000],
        bitly_link=None,
        status="draft",
        views=0,
        likes=0,
        comments=0,
        ready_for_ads=False,
    )
    session.add(item)
    session.flush()
    revenue_loop_attribution_service.record_generation_cost_if_absent(session, item.id)
    logger.info(
        "revenue_loop_content_created",
        content_id=str(item.id),
        platform=platform,
        caption_len=len(caption),
        script_len=len(script),
    )
    return item


SEASONING_TEMPLATES: list[tuple[str, str, str]] = [
    (
        "Building this account the boring way: consistency first.",
        "No hacks — just showing up daily. Drop a 🔥 if you're doing the same.",
        "Follow along — next post breaks down the exact stack I'm testing.",
    ),
    (
        "Small promise: one useful takeaway per post.",
        "Today: the habit that actually moved my energy (not what you'd guess).",
        "Save + follow — full routine drops this week.",
    ),
    (
        "If you're overwhelmed, start smaller than this.",
        "I'm documenting what I try so you don't waste a month guessing.",
        "Comment 'stack' if you want the checklist.",
    ),
    (
        "Proof over hype.",
        "I'm logging what works on-camera so you can copy the pattern, not the product.",
        "Link in bio when I'm allowed to — for now, follow for updates.",
    ),
    (
        "Seasoning mode: low-risk posts while the account warms up.",
        "Real talk — algorithms reward patience more than intensity early on.",
        "Turn on notifications; next one is the framework.",
    ),
]


def generate_seasoning_draft(session: Session, account_id: uuid.UUID) -> ContentItem:
    """
    Template-based draft for WARMING accounts — no OpenAI, marked seasoning_safe in machine_meta.
    """
    from app.models.account import Account
    from app.models.platform import Platform

    account = session.get(Account, account_id)
    if account is None:
        raise ValueError(f"account {account_id} not found")

    pl = session.get(Platform, account.platform_id)
    platform = (pl.slug if pl else "instagram").lower()
    if platform not in ("instagram", "tiktok"):
        platform = "instagram"

    n = (
        session.scalar(
            select(func.count(ContentItem.id)).where(ContentItem.account_id == account_id)
        )
        or 0
    )
    idx = int(n) % len(SEASONING_TEMPLATES)
    hook, body, cta = SEASONING_TEMPLATES[idx]
    caption = f"{hook}\n\n{body}\n\n{cta}\n\n#seasoning #creatorops"
    script = (
        f"Hook (spoken): {hook} "
        f"Body: {body} "
        f"Close: {cta}. "
        "Tone: calm, authentic, no medical claims."
    )

    item = ContentItem(
        id=uuid.uuid4(),
        account_id=account_id,
        machine_meta={"seasoning_safe": True, "tier": "seasoning"},
        platform=platform,
        video_url=None,
        caption=caption[:8000],
        script_text=script[:32000],
        bitly_link=None,
        status="draft",
        views=0,
        likes=0,
        comments=0,
        ready_for_ads=False,
    )
    session.add(item)
    session.flush()
    revenue_loop_attribution_service.record_generation_cost_if_absent(session, item.id)
    logger.info(
        "seasoning_draft_created",
        content_id=str(item.id),
        account_id=str(account_id),
        platform=platform,
    )
    return item


def _parse_json_payload(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        inner = []
        in_block = False
        for line in lines:
            if line.strip().startswith("```"):
                in_block = not in_block
                continue
            if in_block or (not lines[0].strip().startswith("```")):
                inner.append(line)
        text = "\n".join(inner).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise

"""AI generation for product structure, positioning, and pricing suggestions."""

from __future__ import annotations

import json
import uuid
from decimal import Decimal

import httpx
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.product_engine import Product, ProductVersion
from app.services.provider_registry import get_provider_config

logger = structlog.get_logger()


def _safe_json_extract(content: str) -> dict:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end > start:
            return json.loads(content[start : end + 1])
        raise


async def _call_openai_json(
    *,
    api_key: str,
    model: str,
    temperature: float,
    max_tokens: int,
    prompt: str,
) -> dict:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You output strict JSON only."},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        body = response.json()
    content = body["choices"][0]["message"]["content"]
    return _safe_json_extract(content)


async def generate_product_content(
    session: AsyncSession,
    *,
    product: Product,
    brief: str | None = None,
) -> tuple[ProductVersion, dict]:
    cfg = await get_provider_config(session, "openai")
    api_key = cfg.get("openai.api_key", {}).get("value")
    if not api_key:
        raise ValueError("OpenAI API key not configured (provider.openai.api_key)")

    model = cfg.get("openai.model", {}).get("value", "gpt-4o")
    temperature = float(cfg.get("openai.temperature", {}).get("value", 0.7))
    max_tokens = int(cfg.get("openai.max_tokens", {}).get("value", 4096))

    prompt = (
        f"Build a sellable digital product spec for type={product.product_type}.\n"
        f"Name hint: {product.name}\n"
        f"Description: {product.description or ''}\n"
        f"Extra context: {brief or ''}\n\n"
        "Return JSON with keys:\n"
        "title (string), summary (string), structure (object with modules array; each module has title, lessons array of {title, summary}),\n"
        "body_html (string, long-form sales/educational HTML),\n"
        "positioning (string), suggested_price_cents (integer), pricing_rationale (string),\n"
        "quality_score (number 0-1 self-assessed completeness).\n"
    )

    ai = await _call_openai_json(
        api_key=api_key,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        prompt=prompt,
    )

    res = await session.execute(
        select(ProductVersion.version_number)
        .where(ProductVersion.product_id == product.id)
        .order_by(ProductVersion.version_number.desc())
        .limit(1)
    )
    max_v = res.scalar_one_or_none()
    next_ver = (max_v or 0) + 1

    q = float(ai.get("quality_score", 0) or 0)
    product.quality_score = Decimal(str(min(1.0, max(0.0, q))))
    if ai.get("suggested_price_cents"):
        product.suggested_price_cents = int(ai["suggested_price_cents"])

    pv = ProductVersion(
        id=uuid.uuid4(),
        product_id=product.id,
        version_number=next_ver,
        title=str(ai.get("title", product.name))[:500],
        summary=str(ai.get("summary", ""))[:5000] if ai.get("summary") else None,
        structure=ai.get("structure") or {},
        body_html=str(ai.get("body_html", "")) or None,
        ai_model=model,
        ai_metadata={"positioning": ai.get("positioning"), "pricing_rationale": ai.get("pricing_rationale")},
        status="review" if float(product.quality_score) < float(product.quality_threshold) else "draft",
    )
    session.add(pv)

    await session.flush()
    logger.info("product_generation_complete", product_id=str(product.id), version_id=str(pv.id))
    return pv, ai


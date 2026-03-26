import json
import re
import uuid
from difflib import SequenceMatcher

import httpx
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.content_package import ContentPackage
from app.models.content_variant import ContentVariant
from app.models.enums import ContentStatus, ContentVariantType
from app.models.extracted_pattern import ExtractedPattern
from app.models.landing_page import LandingPage
from app.models.niche import Niche
from app.models.offer import Offer
from app.models.platform import Platform
from app.models.user import User
from app.services.provider_registry import get_provider_config_typed


CLAIM_RISK_PATTERNS = [
    r"\bguaranteed\b",
    r"\bguarantee\b",
    r"\b100%\b",
    r"\bno[- ]?risk\b",
    r"\bovernight\b",
    r"\binstant results?\b",
    r"\bget rich\b",
    r"\bcure\b",
    r"\bnever fail\b",
]


PROMPT_PACKS = {
    "default": {
        "tone": "direct, tactical, high-signal, creator-operator mindset",
        "format_rules": [
            "Hook in first sentence",
            "Keep script practical and specific",
            "No hype-only claims",
            "Include clear CTA",
            "Output plain JSON only",
        ],
    },
    "finance": {
        "tone": "compliance-aware, practical, trustworthy",
        "format_rules": [
            "Avoid financial guarantees",
            "Use education framing",
            "Add disclaimer-friendly language",
        ],
    },
    "health": {
        "tone": "supportive, realistic, non-medical-claim",
        "format_rules": [
            "Avoid medical cure claims",
            "Use habit and informational framing",
            "Avoid certainty language",
        ],
    },
    "celebrity_gossip": {
        "tone": "fast, conversational, entertainment-news style without cruelty",
        "format_rules": [
            "Do not assert unverified facts about real people as truth; use framing like reportedly, fans are speculating, sources claim",
            "Avoid defamation, harassment, minors, or medical diagnoses about public figures",
            "No fabricated quotes; if quoting, mark as hypothetical or clearly editorial",
            "Respect trademarks; do not imply official endorsement",
            "Include clear CTA; output plain JSON only",
        ],
    },
    "luxury_designer": {
        "tone": "aspirational, editorial, quality-focused",
        "format_rules": [
            "Do not claim items are authentic/counterfeit unless citing verifiable sources; prefer educational comparison framing",
            "Avoid implying brand endorsement; name brands factually when relevant",
            "Focus on craft, heritage, styling, resale value, and buyer education",
            "No income guarantees tied to purchases",
            "Include clear CTA; output plain JSON only",
        ],
    },
}


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def _safe_json_extract(content: str) -> dict:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end > start:
            return json.loads(content[start : end + 1])
        raise


def _split_hashtags(value: str | list | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        tags = [str(v).strip() for v in value if str(v).strip()]
    else:
        parts = re.split(r"[,\s]+", str(value))
        tags = [p.strip() for p in parts if p.strip()]
    normalized = []
    for tag in tags:
        normalized.append(tag if tag.startswith("#") else f"#{tag}")
    seen = set()
    result = []
    for tag in normalized:
        key = tag.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(tag)
    return result[:20]


def _claim_risk_score(texts: list[str]) -> tuple[float, list[str]]:
    joined = " ".join(texts).lower()
    hits = []
    for pattern in CLAIM_RISK_PATTERNS:
        if re.search(pattern, joined):
            hits.append(pattern)
    score = min(1.0, round(len(hits) * 0.18, 4))
    return score, hits


async def _similarity_score_against_recent(
    session: AsyncSession,
    *,
    script: str,
    platform_id: uuid.UUID,
    niche_id: uuid.UUID,
    limit: int = 30,
) -> float:
    stmt = (
        select(ContentPackage.script)
        .where(
            ContentPackage.platform_id == platform_id,
            ContentPackage.niche_id == niche_id,
        )
        .order_by(desc(ContentPackage.created_at))
        .limit(limit)
    )
    scripts = (await session.execute(stmt)).scalars().all()
    if not scripts:
        return 0.0
    base = _normalize_text(script)
    best = 0.0
    for existing in scripts:
        ratio = SequenceMatcher(None, base, _normalize_text(existing or "")).ratio()
        best = max(best, ratio)
    return round(best, 4)


def _add_disclosure_if_needed(affiliate_angle: str | None, cta_text: str | None) -> str | None:
    text = f"{affiliate_angle or ''} {cta_text or ''}".lower()
    if any(word in text for word in ["affiliate", "commission", "sponsored", "partner"]):
        return "Disclosure: This content may include affiliate links. We may earn a commission at no extra cost to you."
    return "Disclosure: Verify claims and suitability before purchasing."


def _pick_prompt_pack(niche: Niche | None) -> dict:
    if niche is None:
        return PROMPT_PACKS["default"]
    slug = (niche.slug or "").lower()
    if "finance" in slug or "money" in slug:
        return PROMPT_PACKS["finance"]
    if "health" in slug or "fitness" in slug:
        return PROMPT_PACKS["health"]
    if "celebrity" in slug or "gossip" in slug:
        return PROMPT_PACKS["celebrity_gossip"]
    if "luxury" in slug or "designer" in slug:
        return PROMPT_PACKS["luxury_designer"]
    return PROMPT_PACKS["default"]


def _build_generation_prompt(
    *,
    platform: Platform,
    niche: Niche,
    offer: Offer | None,
    landing_page: LandingPage | None,
    pattern: ExtractedPattern | None,
    batch_index: int = 1,
) -> str:
    pack = _pick_prompt_pack(niche)
    pattern_text = (
        f"hook_type={pattern.hook_type}, topic={pattern.topic_category}, narrative={pattern.narrative_format}, cta_style={pattern.cta_style}"
        if pattern
        else "No extracted pattern provided; infer from platform+niche best practices."
    )
    offer_text = (
        f"name={offer.name}, type={offer.offer_type}, payout={offer.payout_amount} ({offer.payout_type}), provider={offer.provider}, url={offer.url}"
        if offer
        else "No offer linked."
    )
    landing_text = (
        f"title={landing_page.title}, slug={landing_page.slug}, cta={landing_page.cta_text}, cta_url={landing_page.cta_url}"
        if landing_page
        else "No landing page linked."
    )
    rules = "; ".join(pack["format_rules"])

    return (
        "You generate high-performing creator content packages.\n"
        f"Platform: {platform.name} ({platform.slug})\n"
        f"Niche: {niche.name} ({niche.slug})\n"
        f"Batch item index: {batch_index}\n"
        f"Tone: {pack['tone']}\n"
        f"Pattern guidance: {pattern_text}\n"
        f"Offer guidance: {offer_text}\n"
        f"Landing page guidance: {landing_text}\n"
        f"Rules: {rules}\n\n"
        "Return valid JSON with keys:\n"
        "title, hook, script, short_caption, long_caption, hashtags, cta, affiliate_angle, "
        "landing_page_recommendation, visual_production_brief, talking_head_variant, faceless_variant, "
        "broll_variant, subtitle_text, metadata_tags, platform_variants.\n"
        "platform_variants must be an array of 2 objects each with keys: name, hook, caption, hashtags, cta."
    )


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
    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=payload,
        )
        if response.status_code == 401:
            raise ValueError("OpenAI authentication failed. Check provider.openai.api_key.")
        if response.status_code == 429:
            raise ValueError("OpenAI rate limit reached. Retry later or reduce batch size.")
        if response.status_code >= 400:
            try:
                detail = response.json()
            except Exception:
                detail = response.text
            raise ValueError(f"OpenAI request failed ({response.status_code}): {detail}")
        body = response.json()
    content = body["choices"][0]["message"]["content"]
    return _safe_json_extract(content)


def _platform_variant_types(platform: Platform) -> list[ContentVariantType]:
    slug = (platform.slug or "").lower()
    if slug in {"instagram", "tiktok", "youtube-shorts", "youtube", "x"}:
        return [
            ContentVariantType.TALKING_HEAD,
            ContentVariantType.FACELESS,
            ContentVariantType.BROLL,
        ]
    return [ContentVariantType.TALKING_HEAD, ContentVariantType.FACELESS]


async def _upsert_default_taxonomy(session: AsyncSession) -> None:
    default_platforms = [
        ("YouTube", "youtube"),
        ("TikTok", "tiktok"),
        ("Instagram", "instagram"),
        ("X", "x"),
        ("Pinterest", "pinterest"),
    ]
    default_niches = [
        ("Creator Marketing", "creator-marketing"),
        ("Technology", "technology"),
        ("Finance", "finance"),
        ("Health", "health"),
        ("Productivity", "productivity"),
        ("Celebrity Gossip", "celebrity-gossip"),
        ("Luxury Designer Goods", "luxury-designer-goods"),
    ]

    for name, slug in default_platforms:
        existing = (
            await session.execute(select(Platform).where(Platform.slug == slug))
        ).scalar_one_or_none()
        if existing is None:
            session.add(Platform(name=name, slug=slug, is_active=True, config={}))

    for name, slug in default_niches:
        existing = (await session.execute(select(Niche).where(Niche.slug == slug))).scalar_one_or_none()
        if existing is None:
            session.add(Niche(name=name, slug=slug, is_active=True))

    await session.commit()


async def get_generation_options(session: AsyncSession) -> dict:
    await _upsert_default_taxonomy(session)
    platforms = (await session.execute(select(Platform).where(Platform.is_active == True))).scalars().all()  # noqa: E712
    niches = (await session.execute(select(Niche).where(Niche.is_active == True))).scalars().all()  # noqa: E712
    offers = (await session.execute(select(Offer).where(Offer.is_active == True))).scalars().all()  # noqa: E712
    pages = (
        await session.execute(select(LandingPage).where(LandingPage.is_published == True))  # noqa: E712
    ).scalars().all()
    patterns = (
        await session.execute(
            select(ExtractedPattern).order_by(desc(ExtractedPattern.created_at)).limit(50)
        )
    ).scalars().all()
    return {
        "platforms": [{"id": str(p.id), "name": p.name, "slug": p.slug} for p in platforms],
        "niches": [{"id": str(n.id), "name": n.name, "slug": n.slug} for n in niches],
        "offers": [{"id": str(o.id), "name": o.name} for o in offers],
        "landing_pages": [{"id": str(l.id), "title": l.title, "slug": l.slug} for l in pages],
        "patterns": [
            {
                "id": str(p.id),
                "hook_type": p.hook_type,
                "topic_category": p.topic_category,
                "monetization_suitability_score": p.monetization_suitability_score,
            }
            for p in patterns
        ],
    }


async def generate_content_package(
    session: AsyncSession,
    *,
    platform_id: uuid.UUID,
    niche_id: uuid.UUID,
    offer_id: uuid.UUID | None,
    landing_page_id: uuid.UUID | None,
    pattern_id: uuid.UUID | None,
    batch_index: int,
    current_user: User,
) -> tuple[ContentPackage, list[ContentVariant], dict]:
    platform = (await session.execute(select(Platform).where(Platform.id == platform_id))).scalar_one_or_none()
    niche = (await session.execute(select(Niche).where(Niche.id == niche_id))).scalar_one_or_none()
    if platform is None or niche is None:
        raise ValueError("Invalid platform_id or niche_id")

    offer = None
    if offer_id:
        offer = (await session.execute(select(Offer).where(Offer.id == offer_id))).scalar_one_or_none()

    landing_page = None
    if landing_page_id:
        landing_page = (
            await session.execute(select(LandingPage).where(LandingPage.id == landing_page_id))
        ).scalar_one_or_none()

    pattern = None
    if pattern_id:
        pattern = (
            await session.execute(select(ExtractedPattern).where(ExtractedPattern.id == pattern_id))
        ).scalar_one_or_none()

    provider = await get_provider_config_typed(session, "openai")
    api_key = provider.get("api_key")
    if not api_key:
        raise ValueError("OpenAI API key not configured. Set provider.openai.api_key in settings.")
    model = provider.get("model") or "gpt-4o"
    max_tokens = int(provider.get("max_tokens") or 4096)
    temperature = float(provider.get("temperature") or 0.7)

    prompt = _build_generation_prompt(
        platform=platform,
        niche=niche,
        offer=offer,
        landing_page=landing_page,
        pattern=pattern,
        batch_index=batch_index,
    )
    ai = await _call_openai_json(
        api_key=api_key,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        prompt=prompt,
    )

    title = str(ai.get("title", "")).strip()
    hook = str(ai.get("hook", "")).strip()
    script = str(ai.get("script", "")).strip()
    if not title or not hook or not script:
        raise ValueError("Model response missing required fields: title/hook/script")

    short_caption = str(ai.get("short_caption", "")).strip() or None
    long_caption = str(ai.get("long_caption", "")).strip() or None
    hashtags = _split_hashtags(ai.get("hashtags"))
    cta_text = str(ai.get("cta", "")).strip() or None
    affiliate_angle = str(ai.get("affiliate_angle", "")).strip() or None
    landing_page_recommendation = str(ai.get("landing_page_recommendation", "")).strip() or None
    visual_brief = str(ai.get("visual_production_brief", "")).strip() or None
    talking_head_variant = str(ai.get("talking_head_variant", "")).strip() or None
    faceless_variant = str(ai.get("faceless_variant", "")).strip() or None
    broll_variant = str(ai.get("broll_variant", "")).strip() or None
    subtitle_text = str(ai.get("subtitle_text", "")).strip() or None
    metadata_tags = _split_hashtags(ai.get("metadata_tags"))

    risk_score, risk_hits = _claim_risk_score(
        [title, hook, script, short_caption or "", long_caption or "", affiliate_angle or ""]
    )
    similarity_score = await _similarity_score_against_recent(
        session,
        script=script,
        platform_id=platform_id,
        niche_id=niche_id,
    )

    disclosure_text = _add_disclosure_if_needed(affiliate_angle, cta_text)
    status = ContentStatus.GENERATED
    if settings.CONTENT_HUMAN_REVIEW_ENABLED and (
        risk_score >= settings.CONTENT_REVIEW_RISK_THRESHOLD
        or similarity_score >= settings.CONTENT_REVIEW_SIMILARITY_THRESHOLD
    ):
        status = ContentStatus.REVIEWING

    package = ContentPackage(
        title=title,
        hook=hook,
        script=script,
        short_caption=short_caption,
        long_caption=long_caption,
        hashtags=hashtags,
        cta_text=cta_text,
        affiliate_angle=affiliate_angle,
        landing_page_recommendation=landing_page_recommendation
        or (landing_page.slug if landing_page else None),
        visual_brief=visual_brief,
        talking_head_variant=talking_head_variant,
        faceless_variant=faceless_variant,
        broll_variant=broll_variant,
        subtitle_text=subtitle_text,
        metadata_tags=metadata_tags,
        disclosure_text=disclosure_text,
        platform_id=platform_id,
        niche_id=niche_id,
        pattern_id=pattern_id,
        offer_id=offer_id,
        status=status.value,
        similarity_score=similarity_score,
        risk_score=risk_score,
        generation_model=model,
        generation_prompt_id=f"pack:{(niche.slug or 'default')}:{platform.slug}",
        created_by_id=current_user.id,
    )
    session.add(package)
    await session.flush()

    generated_platform_variants = ai.get("platform_variants")
    if not isinstance(generated_platform_variants, list):
        generated_platform_variants = []

    variants: list[ContentVariant] = []
    variant_types = _platform_variant_types(platform)
    for idx, variant_type in enumerate(variant_types):
        ai_variant = generated_platform_variants[idx] if idx < len(generated_platform_variants) else {}
        variant = ContentVariant(
            package_id=package.id,
            platform_id=platform_id,
            variant_type=variant_type.value,
            title=str(ai_variant.get("name", title)).strip()[:500] or title,
            hook=str(ai_variant.get("hook", hook)).strip() or hook,
            caption=str(ai_variant.get("caption", short_caption or long_caption or "")).strip()
            or None,
            hashtags=_split_hashtags(ai_variant.get("hashtags") or hashtags),
            cta_text=str(ai_variant.get("cta", cta_text or "")).strip() or cta_text,
            extra_data={
                "risk_hits": risk_hits,
                "source": "openai",
                "batch_index": batch_index,
                "platform_slug": platform.slug,
            },
            status=status.value,
        )
        session.add(variant)
        variants.append(variant)

    await session.commit()
    await session.refresh(package)
    for variant in variants:
        await session.refresh(variant)

    diagnostics = {
        "risk_score": risk_score,
        "risk_hits": risk_hits,
        "similarity_score": similarity_score,
        "status": status.value,
    }
    return package, variants, diagnostics


async def batch_generate_content_packages(
    session: AsyncSession,
    *,
    platform_id: uuid.UUID,
    niche_id: uuid.UUID,
    offer_id: uuid.UUID | None,
    landing_page_id: uuid.UUID | None,
    pattern_id: uuid.UUID | None,
    batch_size: int,
    current_user: User,
) -> list[dict]:
    results = []
    for idx in range(batch_size):
        package, variants, diagnostics = await generate_content_package(
            session,
            platform_id=platform_id,
            niche_id=niche_id,
            offer_id=offer_id,
            landing_page_id=landing_page_id,
            pattern_id=pattern_id,
            batch_index=idx + 1,
            current_user=current_user,
        )
        results.append(
            {
                "package_id": str(package.id),
                "title": package.title,
                "status": package.status,
                "variant_count": len(variants),
                "risk_score": diagnostics["risk_score"],
                "similarity_score": diagnostics["similarity_score"],
            }
        )
    return results


async def clone_winner_content_package(
    session: AsyncSession,
    *,
    source_package_id: uuid.UUID,
    current_user: User,
) -> tuple[ContentPackage, list[ContentVariant]]:
    source = (
        await session.execute(select(ContentPackage).where(ContentPackage.id == source_package_id))
    ).scalar_one_or_none()
    if source is None:
        raise ValueError("Source content package not found")

    clone = ContentPackage(
        title=f"{source.title} (Clone)",
        hook=source.hook,
        script=source.script,
        short_caption=source.short_caption,
        long_caption=source.long_caption,
        hashtags=list(source.hashtags or []),
        cta_text=source.cta_text,
        affiliate_angle=source.affiliate_angle,
        landing_page_recommendation=source.landing_page_recommendation,
        visual_brief=source.visual_brief,
        talking_head_variant=source.talking_head_variant,
        faceless_variant=source.faceless_variant,
        broll_variant=source.broll_variant,
        subtitle_text=source.subtitle_text,
        metadata_tags=list(source.metadata_tags or []),
        disclosure_text=source.disclosure_text,
        platform_id=source.platform_id,
        niche_id=source.niche_id,
        pattern_id=source.pattern_id,
        offer_id=source.offer_id,
        status=ContentStatus.DRAFT.value,
        similarity_score=1.0,
        risk_score=source.risk_score,
        generation_model=source.generation_model,
        generation_prompt_id=f"clone:{source.id}",
        created_by_id=current_user.id,
    )
    session.add(clone)
    await session.flush()

    source_variants = (
        await session.execute(
            select(ContentVariant).where(ContentVariant.package_id == source.id)
        )
    ).scalars().all()
    clones = []
    for variant in source_variants:
        new_variant = ContentVariant(
            package_id=clone.id,
            platform_id=variant.platform_id,
            variant_type=variant.variant_type,
            title=variant.title,
            hook=variant.hook,
            caption=variant.caption,
            hashtags=list(variant.hashtags or []),
            cta_text=variant.cta_text,
            extra_data={**(variant.extra_data or {}), "cloned_from_variant_id": str(variant.id)},
            status=ContentStatus.DRAFT.value,
        )
        session.add(new_variant)
        clones.append(new_variant)

    await session.commit()
    await session.refresh(clone)
    for item in clones:
        await session.refresh(item)
    return clone, clones


async def list_content_packages(
    session: AsyncSession,
    *,
    page: int,
    per_page: int,
    search: str | None,
    status: str | None,
) -> tuple[list[ContentPackage], int]:
    count_stmt = select(func.count(ContentPackage.id))
    data_stmt = select(ContentPackage).order_by(desc(ContentPackage.created_at))
    if search:
        like = f"%{search}%"
        count_stmt = count_stmt.where(ContentPackage.title.ilike(like))
        data_stmt = data_stmt.where(ContentPackage.title.ilike(like))
    if status:
        count_stmt = count_stmt.where(ContentPackage.status == status)
        data_stmt = data_stmt.where(ContentPackage.status == status)

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


async def list_content_variants(session: AsyncSession, package_id: uuid.UUID) -> list[ContentVariant]:
    stmt = (
        select(ContentVariant)
        .where(ContentVariant.package_id == package_id)
        .order_by(ContentVariant.created_at.asc())
    )
    return (await session.execute(stmt)).scalars().all()

import json
import uuid
from datetime import datetime, timezone
from difflib import SequenceMatcher

import httpx
import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content_package import ContentPackage
from app.models.enums import HookMutationStatus
from app.models.hook_mutation import HookMutation
from app.services.provider_registry import get_provider_config

logger = structlog.get_logger()

MUTATION_STRATEGIES = {
    "semantic_variation": (
        "Generate {count} semantic variations of the following hook. "
        "Each variation must preserve the same emotional trigger and structure, "
        "but use completely different words, analogies, or framing. "
        "Maintain the same approximate length. Make each variation distinct enough "
        "to feel like a new hook, not a minor rewording.\n\n"
        "Original hook: \"{hook}\"\n\n"
        "Return a JSON array of strings only, no explanation."
    ),
    "emotional_reframe": (
        "Generate {count} emotionally reframed versions of the following hook. "
        "Each version must target a different emotional trigger "
        "(curiosity, fear, aspiration, urgency, social proof, authority, humor) "
        "while keeping the core topic the same.\n\n"
        "Original hook: \"{hook}\"\n\n"
        "Return a JSON array of strings only, no explanation."
    ),
    "platform_adapt": (
        "Generate {count} platform-optimized versions of the following hook. "
        "Create versions optimized for different platforms: "
        "TikTok (punchy, Gen-Z), YouTube Shorts (curiosity gap), "
        "Instagram Reels (visual-first language), Twitter/X (concise, provocative). "
        "Each should feel native to its platform.\n\n"
        "Original hook: \"{hook}\"\n\n"
        "Return a JSON array of objects with 'platform' and 'hook' keys, no explanation."
    ),
    "escalation": (
        "Generate {count} escalated versions of the following hook. "
        "Each version should be progressively more attention-grabbing, "
        "starting from subtle and moving to bold. "
        "Stay truthful and avoid clickbait-only language.\n\n"
        "Original hook: \"{hook}\"\n\n"
        "Return a JSON array of strings only, no explanation."
    ),
}


async def generate_hook_mutations(
    session: AsyncSession,
    *,
    source_content_package_id: uuid.UUID,
    mutation_count: int = 5,
    mutation_strategy: str = "semantic_variation",
    created_by_id: uuid.UUID | None = None,
) -> list[HookMutation]:
    pkg_stmt = select(ContentPackage).where(
        ContentPackage.id == source_content_package_id
    )
    result = await session.execute(pkg_stmt)
    package = result.scalar_one_or_none()
    if package is None:
        raise ValueError("Source content package not found")

    source_hook = package.hook
    if not source_hook or not source_hook.strip():
        raise ValueError("Source content package has no hook text")

    prompt_template = MUTATION_STRATEGIES.get(mutation_strategy)
    if prompt_template is None:
        raise ValueError(f"Unknown mutation strategy: {mutation_strategy}")

    prompt = prompt_template.format(count=mutation_count, hook=source_hook)

    openai_config = await get_provider_config(session, "openai")
    api_key = openai_config.get("openai.api_key", {}).get("value")
    model = openai_config.get("openai.model", {}).get("value", "gpt-4o")

    if not api_key:
        raise ValueError("OpenAI API key not configured in provider settings")

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a content optimization expert. "
                            "Generate hook variations that maintain high engagement potential. "
                            "Return ONLY valid JSON, no markdown, no explanation."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.9,
                "max_tokens": 2000,
            },
        )
        response.raise_for_status()
        data = response.json()

    raw_content = data["choices"][0]["message"]["content"].strip()

    if raw_content.startswith("```"):
        lines = raw_content.split("\n")
        raw_content = "\n".join(
            lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
        )

    parsed = json.loads(raw_content)

    mutations = []
    items = parsed if isinstance(parsed, list) else [parsed]

    for item in items:
        if isinstance(item, str):
            mutated_hook = item
        elif isinstance(item, dict) and "hook" in item:
            mutated_hook = item["hook"]
        else:
            continue

        similarity = SequenceMatcher(None, source_hook, mutated_hook).ratio()

        mutation = HookMutation(
            id=uuid.uuid4(),
            source_content_package_id=source_content_package_id,
            source_hook=source_hook,
            mutated_hook=mutated_hook,
            mutation_strategy=mutation_strategy,
            similarity_score=similarity,
            status=HookMutationStatus.PENDING.value,
            generation_model=model,
            niche_id=package.niche_id,
            platform_id=package.platform_id,
            created_by_id=created_by_id,
            performance_data={},
        )
        session.add(mutation)
        mutations.append(mutation)

    await session.commit()
    for m in mutations:
        await session.refresh(m)

    logger.info(
        "hook_mutations_generated",
        source_package_id=str(source_content_package_id),
        count=len(mutations),
        strategy=mutation_strategy,
    )

    return mutations


async def update_mutation_status(
    session: AsyncSession,
    mutation_id: uuid.UUID,
    status: str,
) -> HookMutation | None:
    stmt = select(HookMutation).where(HookMutation.id == mutation_id)
    result = await session.execute(stmt)
    mutation = result.scalar_one_or_none()
    if mutation is None:
        return None

    mutation.status = status

    if status == HookMutationStatus.DEPLOYED.value and not mutation.deployed_package_id:
        from app.models.enums import ContentStatus

        source_stmt = select(ContentPackage).where(
            ContentPackage.id == mutation.source_content_package_id
        )
        source = (await session.execute(source_stmt)).scalar_one_or_none()
        if source:
            new_pkg = ContentPackage(
                id=uuid.uuid4(),
                title=f"{source.title} (Hook Mutation)",
                hook=mutation.mutated_hook,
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
                generation_model=source.generation_model,
                generation_prompt_id=f"hook_mutation:{mutation.id}",
                created_by_id=mutation.created_by_id,
            )
            session.add(new_pkg)
            await session.flush()
            mutation.deployed_package_id = new_pkg.id

    await session.commit()
    await session.refresh(mutation)
    return mutation


async def list_hook_mutations(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 50,
    status: str | None = None,
    source_package_id: uuid.UUID | None = None,
    strategy: str | None = None,
) -> tuple[list[HookMutation], int]:
    count_stmt = select(func.count(HookMutation.id))
    data_stmt = select(HookMutation).order_by(desc(HookMutation.created_at))

    if status:
        count_stmt = count_stmt.where(HookMutation.status == status)
        data_stmt = data_stmt.where(HookMutation.status == status)
    if source_package_id:
        count_stmt = count_stmt.where(
            HookMutation.source_content_package_id == source_package_id
        )
        data_stmt = data_stmt.where(
            HookMutation.source_content_package_id == source_package_id
        )
    if strategy:
        count_stmt = count_stmt.where(HookMutation.mutation_strategy == strategy)
        data_stmt = data_stmt.where(HookMutation.mutation_strategy == strategy)

    total = (await session.execute(count_stmt)).scalar() or 0
    data_stmt = data_stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(data_stmt)
    return result.scalars().all(), total


async def get_hook_mutation(
    session: AsyncSession, mutation_id: uuid.UUID
) -> HookMutation | None:
    stmt = select(HookMutation).where(HookMutation.id == mutation_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_mutation_strategies() -> list[dict]:
    return [
        {
            "key": key,
            "name": key.replace("_", " ").title(),
            "description": template.split(".")[0] + ".",
        }
        for key, template in MUTATION_STRATEGIES.items()
    ]

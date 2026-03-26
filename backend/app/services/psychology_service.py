import random
import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.psychology import (
    ContentPsychologyMap,
    PsychologyAngle,
    PsychologyPerformance,
    PsychologyProfile,
)

logger = structlog.get_logger()

CTA_PSYCHOLOGY_TYPES = [
    "soft_discovery",
    "identity_alignment",
    "curiosity_bridge",
    "solution_reveal",
    "proof_tease",
    "relief_prompt",
    "aspirational_pull",
]

COMMON_OBJECTIONS = [
    "I already tried everything",
    "This sounds fake",
    "I don't have time",
    "It won't work for me",
    "This is just another scam",
    "Supplements never do anything",
    "I'm too old / too far gone",
]


async def get_profile_for_niche(
    session: AsyncSession, niche: str
) -> PsychologyProfile | None:
    stmt = select(PsychologyProfile).where(PsychologyProfile.niche == niche)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_best_angles_for_niche(
    session: AsyncSession, niche: str, limit: int = 5
) -> list[PsychologyAngle]:
    perf_subq = (
        select(
            PsychologyPerformance.psychology_angle_id,
            func.coalesce(func.avg(PsychologyPerformance.revenue_score), 0).label("perf_score"),
        )
        .group_by(PsychologyPerformance.psychology_angle_id)
        .subquery()
    )

    stmt = (
        select(PsychologyAngle)
        .outerjoin(perf_subq, perf_subq.c.psychology_angle_id == PsychologyAngle.id)
        .where(PsychologyAngle.niche == niche)
        .order_by(
            desc(func.coalesce(perf_subq.c.perf_score, PsychologyAngle.persuasion_score))
        )
        .limit(limit)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def score_angle_for_offer(
    session: AsyncSession, niche: str, offer_type: str, angle_id: uuid.UUID
) -> float:
    angle = (
        await session.execute(
            select(PsychologyAngle).where(PsychologyAngle.id == angle_id)
        )
    ).scalar_one_or_none()
    if angle is None:
        return 0.0

    base_score = angle.persuasion_score * 0.4 + angle.buyer_intent_score * 0.6

    offer_boosts = {
        "affiliate": {"hidden_cause": 0.15, "myth_breaker": 0.1, "fast_fix": 0.2},
        "product": {"system_upgrade": 0.15, "identity_shift": 0.1},
        "service": {"emotional_relief": 0.15, "problem_solution": 0.1},
        "leadgen": {"insider_truth": 0.15, "what_no_one_tells_you": 0.2},
    }
    boost = offer_boosts.get(offer_type, {}).get(angle.angle_type, 0)
    return min(1.0, base_score + boost)


async def build_psychology_brief(
    session: AsyncSession,
    niche: str,
    trend_context: dict | None = None,
    offer_context: dict | None = None,
) -> dict:
    profile = await get_profile_for_niche(session, niche)
    if profile is None:
        return {"error": "No psychology profile for niche", "niche": niche}

    angles = await get_best_angles_for_niche(session, niche, limit=3)
    best_angle = angles[0] if angles else None

    desires = profile.primary_desires if isinstance(profile.primary_desires, list) else list(profile.primary_desires.values()) if profile.primary_desires else []
    fears = profile.primary_fears if isinstance(profile.primary_fears, list) else list(profile.primary_fears.values()) if profile.primary_fears else []
    frustrations = profile.primary_frustrations if isinstance(profile.primary_frustrations, list) else list(profile.primary_frustrations.values()) if profile.primary_frustrations else []
    triggers = profile.emotional_triggers if isinstance(profile.emotional_triggers, list) else list(profile.emotional_triggers.values()) if profile.emotional_triggers else []
    trust = profile.trust_drivers if isinstance(profile.trust_drivers, list) else list(profile.trust_drivers.values()) if profile.trust_drivers else []
    objections = profile.objection_patterns if isinstance(profile.objection_patterns, list) else list(profile.objection_patterns.values()) if profile.objection_patterns else []

    selected_desire = random.choice(desires) if desires else None
    selected_fear = random.choice(fears) if fears else None
    selected_frustration = random.choice(frustrations) if frustrations else None
    selected_trigger = random.choice(triggers) if triggers else None
    selected_trust = random.choice(trust) if trust else None
    selected_objection = random.choice(objections) if objections else None
    selected_cta = random.choice(CTA_PSYCHOLOGY_TYPES)

    brief = {
        "niche": niche,
        "avatar_name": profile.avatar_name,
        "primary_emotion": selected_trigger,
        "desire_target": selected_desire,
        "fear_target": selected_fear,
        "frustration_target": selected_frustration,
        "trust_driver": selected_trust,
        "objection_to_handle": selected_objection,
        "cta_psychology_type": selected_cta,
        "persuasion_angle": {
            "name": best_angle.angle_name if best_angle else None,
            "type": best_angle.angle_type if best_angle else None,
            "emotion": best_angle.emotion_type if best_angle else None,
        } if best_angle else None,
        "buyer_intent_band": best_angle.buyer_intent_score if best_angle else 0.5,
        "content_tone_rules": profile.content_tone_rules,
        "buying_motives": profile.buying_motives,
    }

    if trend_context:
        brief["trend_topic"] = trend_context.get("topic")
        brief["trend_hook_guess"] = trend_context.get("hook_guess")

    if offer_context:
        brief["offer_name"] = offer_context.get("name")
        brief["offer_type"] = offer_context.get("type")

    return brief


async def enrich_content_prompt_with_psychology(
    session: AsyncSession,
    niche: str,
    base_prompt: str,
    trend_context: dict | None = None,
    offer_context: dict | None = None,
) -> tuple[str, dict]:
    brief = await build_psychology_brief(session, niche, trend_context, offer_context)

    if "error" in brief:
        return base_prompt, brief

    psychology_injection = f"""
PSYCHOLOGY BRIEF:
- Target Avatar: {brief['avatar_name']}
- Primary Emotion: {brief['primary_emotion']}
- Desire to Activate: {brief['desire_target']}
- Fear to Surface: {brief['fear_target']}
- Frustration to Validate: {brief['frustration_target']}
- Trust Driver: {brief['trust_driver']}
- Objection to Neutralize: {brief['objection_to_handle']}
- CTA Style: {brief['cta_psychology_type']}
- Persuasion Angle: {brief['persuasion_angle']['name'] if brief.get('persuasion_angle') else 'general'}
- Buyer Intent Level: {brief['buyer_intent_band']}

RULES:
- Open with content that activates the primary emotion
- Validate the frustration early in the script
- Surface the fear subtly without being alarmist
- Present the solution aligned with the desire
- Build trust using the trust driver pattern
- Neutralize the objection naturally within the narrative
- Close with a CTA that matches the {brief['cta_psychology_type']} style
"""
    enriched = base_prompt + "\n\n" + psychology_injection
    return enriched, brief


async def save_content_psychology_map(
    session: AsyncSession,
    content_package_id: uuid.UUID,
    brief: dict,
    profile_id: uuid.UUID | None = None,
    angle_id: uuid.UUID | None = None,
) -> ContentPsychologyMap:
    mapping = ContentPsychologyMap(
        id=uuid.uuid4(),
        content_package_id=content_package_id,
        psychology_profile_id=profile_id,
        psychology_angle_id=angle_id,
        emotional_trigger=brief.get("primary_emotion"),
        desire_target=brief.get("desire_target"),
        fear_target=brief.get("fear_target"),
        objection_handled=brief.get("objection_to_handle"),
        trust_driver_used=brief.get("trust_driver"),
        persuasion_score=brief.get("buyer_intent_band", 0),
        revenue_score=0,
    )
    session.add(mapping)
    await session.commit()
    await session.refresh(mapping)
    return mapping


async def rank_psychology_performance(
    session: AsyncSession, niche: str | None = None, limit: int = 20
) -> list[dict]:
    stmt = (
        select(PsychologyPerformance)
        .order_by(desc(PsychologyPerformance.revenue_score))
        .limit(limit)
    )
    if niche:
        stmt = stmt.where(PsychologyPerformance.niche == niche)

    result = await session.execute(stmt)
    rows = result.scalars().all()
    return [
        {
            "id": str(r.id),
            "niche": r.niche,
            "platform": r.platform,
            "emotion_type": r.emotion_type,
            "cta_type": r.cta_type,
            "avg_views": r.avg_views,
            "avg_retention": r.avg_retention,
            "avg_ctr": r.avg_ctr,
            "avg_conversions": r.avg_conversions,
            "revenue_score": r.revenue_score,
            "sample_size": r.sample_size,
        }
        for r in rows
    ]


async def get_best_emotional_triggers_by_platform(
    session: AsyncSession, platform: str, limit: int = 10
) -> list[dict]:
    stmt = (
        select(
            PsychologyPerformance.emotion_type,
            func.avg(PsychologyPerformance.revenue_score).label("avg_rev"),
            func.sum(PsychologyPerformance.sample_size).label("total_samples"),
        )
        .where(PsychologyPerformance.platform == platform)
        .group_by(PsychologyPerformance.emotion_type)
        .order_by(desc("avg_rev"))
        .limit(limit)
    )
    result = await session.execute(stmt)
    return [
        {"emotion_type": row[0], "avg_revenue_score": float(row[1]), "total_samples": int(row[2])}
        for row in result.all()
    ]


async def update_psychology_performance(
    session: AsyncSession,
    *,
    niche: str,
    platform: str,
    angle_id: uuid.UUID | None,
    emotion_type: str,
    cta_type: str | None,
    views: float,
    retention: float,
    ctr: float,
    conversions: float,
    revenue: float,
) -> PsychologyPerformance:
    stmt = select(PsychologyPerformance).where(
        PsychologyPerformance.niche == niche,
        PsychologyPerformance.platform == platform,
        PsychologyPerformance.emotion_type == emotion_type,
    )
    if angle_id:
        stmt = stmt.where(PsychologyPerformance.psychology_angle_id == angle_id)

    result = await session.execute(stmt)
    perf = result.scalar_one_or_none()

    if perf is None:
        perf = PsychologyPerformance(
            id=uuid.uuid4(),
            niche=niche,
            platform=platform,
            psychology_angle_id=angle_id,
            emotion_type=emotion_type,
            cta_type=cta_type,
            avg_views=views,
            avg_retention=retention,
            avg_ctr=ctr,
            avg_conversions=conversions,
            revenue_score=revenue,
            sample_size=1,
        )
        session.add(perf)
    else:
        n = perf.sample_size
        perf.avg_views = (perf.avg_views * n + views) / (n + 1)
        perf.avg_retention = (perf.avg_retention * n + retention) / (n + 1)
        perf.avg_ctr = (perf.avg_ctr * n + ctr) / (n + 1)
        perf.avg_conversions = (perf.avg_conversions * n + conversions) / (n + 1)
        perf.revenue_score = (perf.revenue_score * n + revenue) / (n + 1)
        perf.sample_size = n + 1

    await session.commit()
    await session.refresh(perf)
    return perf


async def create_profile(
    session: AsyncSession, **kwargs
) -> PsychologyProfile:
    profile = PsychologyProfile(id=uuid.uuid4(), **kwargs)
    session.add(profile)
    await session.commit()
    await session.refresh(profile)
    return profile


async def create_angle(
    session: AsyncSession, **kwargs
) -> PsychologyAngle:
    angle = PsychologyAngle(id=uuid.uuid4(), **kwargs)
    session.add(angle)
    await session.commit()
    await session.refresh(angle)
    return angle


async def list_profiles(session: AsyncSession) -> list[PsychologyProfile]:
    result = await session.execute(
        select(PsychologyProfile).order_by(PsychologyProfile.niche)
    )
    return list(result.scalars().all())


async def list_angles(
    session: AsyncSession, niche: str | None = None
) -> list[PsychologyAngle]:
    stmt = select(PsychologyAngle).order_by(desc(PsychologyAngle.persuasion_score))
    if niche:
        stmt = stmt.where(PsychologyAngle.niche == niche)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_psychology_summary(session: AsyncSession) -> dict:
    profiles = (await session.execute(select(func.count(PsychologyProfile.id)))).scalar() or 0
    angles = (await session.execute(select(func.count(PsychologyAngle.id)))).scalar() or 0
    mappings = (await session.execute(select(func.count(ContentPsychologyMap.id)))).scalar() or 0
    return {"total_profiles": profiles, "total_angles": angles, "total_mappings": mappings}

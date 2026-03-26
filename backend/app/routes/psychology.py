import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import audit_service, psychology_service

router = APIRouter(prefix="/psychology", tags=["psychology"])


@router.get("/profiles")
async def list_profiles(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    profiles = await psychology_service.list_profiles(session)
    return [
        {
            "id": str(p.id),
            "niche": p.niche,
            "avatar_name": p.avatar_name,
            "primary_desires": p.primary_desires,
            "primary_fears": p.primary_fears,
            "primary_frustrations": p.primary_frustrations,
            "emotional_triggers": p.emotional_triggers,
            "trust_drivers": p.trust_drivers,
            "objection_patterns": p.objection_patterns,
            "buying_motives": p.buying_motives,
            "content_tone_rules": p.content_tone_rules,
            "cta_preferences": p.cta_preferences,
        }
        for p in profiles
    ]


@router.post("/profiles", status_code=201)
async def create_profile(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    profile = await psychology_service.create_profile(session, **data)
    await audit_service.write_audit_log(
        session, action="create_psychology_profile", resource_type="psychology_profile",
        resource_id=str(profile.id), user_id=current_user.id,
        details={"niche": profile.niche},
    )
    return {"id": str(profile.id), "niche": profile.niche}


@router.get("/profiles/{niche}")
async def get_profile(
    niche: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    profile = await psychology_service.get_profile_for_niche(session, niche)
    if not profile:
        raise HTTPException(404, "Profile not found")
    return {
        "id": str(profile.id),
        "niche": profile.niche,
        "avatar_name": profile.avatar_name,
        "primary_desires": profile.primary_desires,
        "primary_fears": profile.primary_fears,
        "primary_frustrations": profile.primary_frustrations,
        "emotional_triggers": profile.emotional_triggers,
        "trust_drivers": profile.trust_drivers,
        "objection_patterns": profile.objection_patterns,
        "buying_motives": profile.buying_motives,
        "content_tone_rules": profile.content_tone_rules,
        "cta_preferences": profile.cta_preferences,
    }


@router.get("/angles")
async def list_angles(
    niche: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    angles = await psychology_service.list_angles(session, niche)
    return [
        {
            "id": str(a.id),
            "niche": a.niche,
            "angle_name": a.angle_name,
            "angle_type": a.angle_type,
            "description": a.description,
            "emotion_type": a.emotion_type,
            "persuasion_score": a.persuasion_score,
            "buyer_intent_score": a.buyer_intent_score,
            "recommended_cta_style": a.recommended_cta_style,
            "recommended_content_length": a.recommended_content_length,
        }
        for a in angles
    ]


@router.post("/angles", status_code=201)
async def create_angle(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    angle = await psychology_service.create_angle(session, **data)
    await audit_service.write_audit_log(
        session, action="create_psychology_angle", resource_type="psychology_angle",
        resource_id=str(angle.id), user_id=current_user.id,
        details={"niche": angle.niche, "angle_type": angle.angle_type},
    )
    return {"id": str(angle.id), "angle_name": angle.angle_name}


@router.get("/angles/best")
async def best_angles(
    niche: str = Query(...),
    limit: int = Query(5, ge=1, le=20),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    angles = await psychology_service.get_best_angles_for_niche(session, niche, limit)
    return [
        {"id": str(a.id), "angle_name": a.angle_name, "angle_type": a.angle_type, "persuasion_score": a.persuasion_score}
        for a in angles
    ]


@router.post("/brief")
async def build_brief(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "content_manager")),
):
    brief = await psychology_service.build_psychology_brief(
        session,
        niche=data["niche"],
        trend_context=data.get("trend_context"),
        offer_context=data.get("offer_context"),
    )
    return brief


@router.get("/performance")
async def performance_rankings(
    niche: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await psychology_service.rank_psychology_performance(session, niche, limit)


@router.get("/triggers/{platform}")
async def best_triggers_by_platform(
    platform: str,
    limit: int = Query(10, ge=1, le=50),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await psychology_service.get_best_emotional_triggers_by_platform(session, platform, limit)


@router.get("/summary")
async def psychology_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await psychology_service.get_psychology_summary(session)

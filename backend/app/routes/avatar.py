import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.avatar import AvatarPersona, AvatarRenderJob, AvatarRenderOutput, AvatarTemplate, VoiceProfile
from app.models.user import User
from app.services import audit_service, avatar_render_service

router = APIRouter(prefix="/avatar", tags=["avatar"])


# ── Personas ──────────────────────────────────────────────────────────
@router.get("/personas")
async def list_personas(
    niche: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    personas = await avatar_render_service.list_personas(session, niche)
    return [
        {
            "id": str(p.id), "provider": p.provider, "persona_name": p.persona_name,
            "niche": p.niche, "gender_presentation": p.gender_presentation,
            "style_label": p.style_label, "trust_profile": p.trust_profile,
            "is_active": p.is_active,
        }
        for p in personas
    ]


@router.post("/personas", status_code=201)
async def create_persona(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    persona = AvatarPersona(
        id=uuid.uuid4(),
        provider=data["provider"],
        provider_avatar_id=data["provider_avatar_id"],
        persona_name=data["persona_name"],
        niche=data.get("niche"),
        gender_presentation=data.get("gender_presentation"),
        style_label=data.get("style_label"),
        trust_profile=data.get("trust_profile"),
        age_band=data.get("age_band"),
        accent_profile=data.get("accent_profile"),
        default_voice_id=data.get("default_voice_id"),
        default_template_id=data.get("default_template_id"),
        default_scene_preset=data.get("default_scene_preset"),
        is_active=True,
        metadata_json=data.get("metadata_json", {}),
    )
    session.add(persona)
    await session.commit()
    await session.refresh(persona)
    await audit_service.write_audit_log(
        session, action="create_avatar_persona", resource_type="avatar_persona",
        resource_id=str(persona.id), user_id=current_user.id,
        details={"name": persona.persona_name, "provider": persona.provider},
    )
    return {"id": str(persona.id), "persona_name": persona.persona_name}


@router.put("/personas/{persona_id}/toggle")
async def toggle_persona(
    persona_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    result = await session.execute(select(AvatarPersona).where(AvatarPersona.id == persona_id))
    persona = result.scalar_one_or_none()
    if not persona:
        raise HTTPException(404, "Persona not found")
    persona.is_active = not persona.is_active
    await session.commit()
    return {"id": str(persona.id), "is_active": persona.is_active}


# ── Voices ────────────────────────────────────────────────────────────
@router.get("/voices")
async def list_voices(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    voices = await avatar_render_service.list_voices(session)
    return [
        {
            "id": str(v.id), "provider": v.provider, "voice_name": v.voice_name,
            "language_code": v.language_code, "tone_profile": v.tone_profile,
            "niche_fit": v.niche_fit, "is_active": v.is_active,
        }
        for v in voices
    ]


@router.post("/voices", status_code=201)
async def create_voice(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    voice = VoiceProfile(
        id=uuid.uuid4(),
        provider=data["provider"],
        provider_voice_id=data["provider_voice_id"],
        voice_name=data["voice_name"],
        language_code=data.get("language_code", "en-US"),
        gender_presentation=data.get("gender_presentation"),
        tone_profile=data.get("tone_profile"),
        cadence_profile=data.get("cadence_profile"),
        niche_fit=data.get("niche_fit"),
        is_active=True,
        metadata_json=data.get("metadata_json", {}),
    )
    session.add(voice)
    await session.commit()
    await session.refresh(voice)
    return {"id": str(voice.id), "voice_name": voice.voice_name}


# ── Templates ─────────────────────────────────────────────────────────
@router.get("/templates")
async def list_templates(
    platform: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    templates = await avatar_render_service.list_templates(session, platform)
    return [
        {
            "id": str(t.id), "provider": t.provider, "template_name": t.template_name,
            "niche": t.niche, "platform": t.platform, "format_type": t.format_type,
            "cta_slot_enabled": t.cta_slot_enabled, "is_active": t.is_active,
        }
        for t in templates
    ]


@router.post("/templates", status_code=201)
async def create_template(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    tmpl = AvatarTemplate(
        id=uuid.uuid4(),
        provider=data["provider"],
        provider_template_id=data.get("provider_template_id"),
        template_name=data["template_name"],
        niche=data.get("niche"),
        platform=data.get("platform"),
        format_type=data.get("format_type"),
        background_style=data.get("background_style"),
        subtitle_style=data.get("subtitle_style"),
        cta_slot_enabled=data.get("cta_slot_enabled", True),
        branding_slot_enabled=data.get("branding_slot_enabled", False),
        layout_json=data.get("layout_json", {}),
        is_active=True,
    )
    session.add(tmpl)
    await session.commit()
    await session.refresh(tmpl)
    return {"id": str(tmpl.id), "template_name": tmpl.template_name}


# ── Render Jobs ───────────────────────────────────────────────────────
@router.get("/render-jobs")
async def list_render_jobs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    jobs, total = await avatar_render_service.list_render_jobs(session, page, per_page, status)
    return {
        "items": [
            {
                "id": str(j.id), "provider": j.provider, "render_mode": j.render_mode,
                "status": j.status, "started_at": j.started_at, "completed_at": j.completed_at,
                "error_message": j.error_message,
                "outputs_count": len(j.outputs) if j.outputs else 0,
            }
            for j in jobs
        ],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


@router.post("/render-jobs", status_code=201)
async def create_render_job(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    job = await avatar_render_service.create_render_job(
        session,
        content_package_id=data.get("content_package_id"),
        content_variant_id=data.get("content_variant_id"),
        provider=data.get("provider", "heygen"),
        persona_id=data.get("persona_id"),
        voice_profile_id=data.get("voice_profile_id"),
        avatar_template_id=data.get("avatar_template_id"),
        render_mode=data.get("render_mode", "provider_script_mode"),
        source_script=data.get("source_script"),
        source_audio_path=data.get("source_audio_path"),
    )
    await audit_service.write_audit_log(
        session, action="create_render_job", resource_type="avatar_render_job",
        resource_id=str(job.id), user_id=current_user.id,
        details={"provider": job.provider, "mode": job.render_mode},
    )
    return {"id": str(job.id), "status": job.status}


@router.post("/render-jobs/{job_id}/execute")
async def execute_render_job(
    job_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    job = await avatar_render_service.execute_render_job(session, job_id)
    return {"id": str(job.id), "status": job.status, "provider_job_id": job.provider_job_id}


@router.post("/render-jobs/{job_id}/poll")
async def poll_render_job(
    job_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    job = await avatar_render_service.poll_render_status(session, job_id)
    return {"id": str(job.id), "status": job.status, "provider_video_id": job.provider_video_id}


# ── Render Outputs ────────────────────────────────────────────────────
@router.get("/render-outputs/{job_id}")
async def get_render_outputs(
    job_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    from sqlalchemy import select as sel
    result = await session.execute(
        sel(AvatarRenderOutput).where(AvatarRenderOutput.render_job_id == job_id)
    )
    outputs = result.scalars().all()
    return [
        {
            "id": str(o.id), "render_job_id": str(o.render_job_id),
            "raw_provider_url": o.raw_provider_url, "local_storage_path": o.local_storage_path,
            "duration_seconds": o.duration_seconds, "qc_status": o.qc_status, "qc_notes": o.qc_notes,
            "subtitles_burned": o.subtitles_burned, "cta_added": o.cta_added,
        }
        for o in outputs
    ]


# ── Provider Sync ─────────────────────────────────────────────────────
@router.post("/sync/{provider_name}")
async def sync_provider(
    provider_name: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    from app.providers.avatar import get_avatar_provider
    provider = get_avatar_provider(provider_name)
    if not provider:
        raise HTTPException(400, f"Unknown provider: {provider_name}")

    try:
        avatars = await provider.list_avatars(session)
        voices = await provider.list_voices(session)
    except Exception as e:
        raise HTTPException(502, f"Provider sync failed: {str(e)}")

    await audit_service.write_audit_log(
        session, action="sync_avatar_provider", resource_type="avatar_provider",
        resource_id=provider_name, user_id=current_user.id,
        details={"avatars_found": len(avatars), "voices_found": len(voices)},
    )
    return {"provider": provider_name, "avatars": avatars, "voices": voices}


@router.post("/providers/{provider_name}/validate")
async def validate_provider(
    provider_name: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    from app.providers.avatar import get_avatar_provider
    provider = get_avatar_provider(provider_name)
    if not provider:
        raise HTTPException(400, f"Unknown provider: {provider_name}")
    return await provider.validate_credentials(session)


# ── TTS ───────────────────────────────────────────────────────────────
@router.post("/tts/generate")
async def generate_tts(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    from app.services.tts_service import generate_speech
    path = await generate_speech(
        session,
        text=data["text"],
        voice=data.get("voice", "alloy"),
        model=data.get("model", "tts-1-hd"),
        speed=data.get("speed", 1.0),
    )
    return {"audio_path": path}


# ── Summary ───────────────────────────────────────────────────────────
@router.get("/summary")
async def avatar_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await avatar_render_service.get_avatar_summary(session)

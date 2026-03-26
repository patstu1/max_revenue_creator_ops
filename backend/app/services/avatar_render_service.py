import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.avatar import (
    AvatarPerformanceMetric,
    AvatarPersona,
    AvatarRenderJob,
    AvatarRenderOutput,
    AvatarTemplate,
    VoiceProfile,
)
from app.models.content_package import ContentPackage
from app.models.content_variant import ContentVariant
from app.models.media_asset import MediaAsset

logger = structlog.get_logger()


async def create_render_job(
    session: AsyncSession,
    *,
    content_package_id: uuid.UUID | None = None,
    content_variant_id: uuid.UUID | None = None,
    provider: str,
    persona_id: uuid.UUID | None = None,
    voice_profile_id: uuid.UUID | None = None,
    avatar_template_id: uuid.UUID | None = None,
    render_mode: str = "provider_script_mode",
    source_script: str | None = None,
    source_audio_path: str | None = None,
) -> AvatarRenderJob:
    job = AvatarRenderJob(
        id=uuid.uuid4(),
        content_package_id=content_package_id,
        content_variant_id=content_variant_id,
        provider=provider,
        persona_id=persona_id,
        voice_profile_id=voice_profile_id,
        avatar_template_id=avatar_template_id,
        render_mode=render_mode,
        source_script=source_script,
        source_audio_path=source_audio_path,
        status="pending",
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return job


async def execute_render_job(
    session: AsyncSession, job_id: uuid.UUID
) -> AvatarRenderJob:
    stmt = (
        select(AvatarRenderJob)
        .where(AvatarRenderJob.id == job_id)
        .options(
            selectinload(AvatarRenderJob.persona),
            selectinload(AvatarRenderJob.voice_profile),
            selectinload(AvatarRenderJob.avatar_template),
        )
    )
    result = await session.execute(stmt)
    job = result.scalar_one_or_none()
    if job is None:
        raise ValueError("Render job not found")

    job.status = "rendering"
    job.started_at = datetime.now(timezone.utc)
    await session.commit()

    try:
        from app.providers.avatar import get_avatar_provider

        provider = get_avatar_provider(job.provider)
        if provider is None:
            raise ValueError(f"Avatar provider '{job.provider}' not available")

        persona = job.persona
        voice = job.voice_profile
        template = job.avatar_template

        if job.render_mode == "provider_script_mode":
            provider_result = await provider.create_video_from_script(
                session,
                script=job.source_script or "",
                avatar_id=persona.provider_avatar_id if persona else None,
                voice_id=voice.provider_voice_id if voice else None,
                template_id=template.provider_template_id if template else None,
            )
        elif job.render_mode == "provider_audio_mode":
            provider_result = await provider.create_video_from_audio(
                session,
                audio_path=job.source_audio_path or "",
                avatar_id=persona.provider_avatar_id if persona else None,
                template_id=template.provider_template_id if template else None,
            )
        else:
            provider_result = await provider.create_video_from_script(
                session,
                script=job.source_script or "",
                avatar_id=persona.provider_avatar_id if persona else None,
                voice_id=voice.provider_voice_id if voice else None,
                template_id=template.provider_template_id if template else None,
            )

        job.provider_job_id = provider_result.get("job_id")
        job.provider_video_id = provider_result.get("video_id")
        job.status = "submitted"
        job.logs_json = {
            **job.logs_json,
            "submitted_at": datetime.now(timezone.utc).isoformat(),
            "provider_response": provider_result,
        }
        await session.commit()

        logger.info(
            "render_job_submitted",
            job_id=str(job.id),
            provider=job.provider,
            provider_job_id=job.provider_job_id,
        )
        return job

    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        job.completed_at = datetime.now(timezone.utc)
        job.logs_json = {
            **job.logs_json,
            "error": str(e),
            "failed_at": datetime.now(timezone.utc).isoformat(),
        }
        await session.commit()

        logger.error("render_job_failed", job_id=str(job.id), error=str(e))

        await _attempt_fallback(session, job)
        return job


async def poll_render_status(
    session: AsyncSession, job_id: uuid.UUID
) -> AvatarRenderJob:
    stmt = select(AvatarRenderJob).where(AvatarRenderJob.id == job_id)
    result = await session.execute(stmt)
    job = result.scalar_one_or_none()
    if job is None:
        raise ValueError("Render job not found")

    if job.status not in ("submitted", "rendering"):
        return job

    from app.providers.avatar import get_avatar_provider

    provider = get_avatar_provider(job.provider)
    if provider is None:
        return job

    status_result = await provider.get_render_status(
        session, job_id=job.provider_job_id or ""
    )

    provider_status = status_result.get("status", "unknown")

    if provider_status in ("completed", "done", "ready"):
        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc)
        job.provider_video_id = status_result.get("video_id", job.provider_video_id)

        video_url = status_result.get("video_url")
        if video_url:
            output = AvatarRenderOutput(
                id=uuid.uuid4(),
                render_job_id=job.id,
                raw_provider_url=video_url,
                raw_provider_asset_id=job.provider_video_id,
                qc_status="pending",
            )
            session.add(output)

        job.logs_json = {
            **job.logs_json,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "provider_status": status_result,
        }

    elif provider_status in ("failed", "error"):
        job.status = "failed"
        job.error_message = status_result.get("error", "Provider render failed")
        job.completed_at = datetime.now(timezone.utc)

    await session.commit()
    await session.refresh(job)
    return job


async def _attempt_fallback(
    session: AsyncSession, failed_job: AvatarRenderJob
) -> AvatarRenderJob | None:
    from app.services.provider_registry import get_provider_config

    avatar_config = await get_provider_config(session, "avatar")
    enable_fallback = avatar_config.get("enable_fallback", False)
    fallback_provider = avatar_config.get("fallback_provider")

    if not enable_fallback or not fallback_provider:
        return None

    if failed_job.provider == fallback_provider:
        return None

    logger.info(
        "attempting_render_fallback",
        original_job=str(failed_job.id),
        fallback_provider=fallback_provider,
    )

    fallback_job = await create_render_job(
        session,
        content_package_id=failed_job.content_package_id,
        content_variant_id=failed_job.content_variant_id,
        provider=fallback_provider,
        persona_id=failed_job.persona_id,
        voice_profile_id=failed_job.voice_profile_id,
        avatar_template_id=failed_job.avatar_template_id,
        render_mode=failed_job.render_mode,
        source_script=failed_job.source_script,
        source_audio_path=failed_job.source_audio_path,
    )
    fallback_job.logs_json = {"fallback_from": str(failed_job.id)}
    await session.commit()

    return fallback_job


async def select_best_persona(
    session: AsyncSession,
    niche: str,
    platform: str | None = None,
) -> AvatarPersona | None:
    perf_subq = (
        select(
            AvatarPerformanceMetric.persona_id,
            func.avg(AvatarPerformanceMetric.avg_revenue).label("avg_rev"),
        )
        .group_by(AvatarPerformanceMetric.persona_id)
        .subquery()
    )

    stmt = (
        select(AvatarPersona)
        .outerjoin(perf_subq, perf_subq.c.persona_id == AvatarPersona.id)
        .where(AvatarPersona.is_active == True)
    )
    if niche:
        stmt = stmt.where(
            (AvatarPersona.niche == niche) | (AvatarPersona.niche.is_(None))
        )

    stmt = stmt.order_by(desc(func.coalesce(perf_subq.c.avg_rev, 0))).limit(1)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def select_best_voice(
    session: AsyncSession,
    niche: str | None = None,
) -> VoiceProfile | None:
    stmt = (
        select(VoiceProfile)
        .where(VoiceProfile.is_active == True)
    )
    if niche:
        stmt = stmt.where(
            (VoiceProfile.niche_fit == niche) | (VoiceProfile.niche_fit.is_(None))
        )
    stmt = stmt.limit(1)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def select_best_template(
    session: AsyncSession,
    platform: str | None = None,
    niche: str | None = None,
) -> AvatarTemplate | None:
    stmt = select(AvatarTemplate).where(AvatarTemplate.is_active == True)
    if platform:
        stmt = stmt.where(
            (AvatarTemplate.platform == platform) | (AvatarTemplate.platform.is_(None))
        )
    if niche:
        stmt = stmt.where(
            (AvatarTemplate.niche == niche) | (AvatarTemplate.niche.is_(None))
        )
    stmt = stmt.limit(1)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def list_render_jobs(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    status: str | None = None,
) -> tuple[list[AvatarRenderJob], int]:
    count_stmt = select(func.count(AvatarRenderJob.id))
    data_stmt = (
        select(AvatarRenderJob)
        .options(selectinload(AvatarRenderJob.outputs))
        .order_by(desc(AvatarRenderJob.created_at))
    )

    if status:
        count_stmt = count_stmt.where(AvatarRenderJob.status == status)
        data_stmt = data_stmt.where(AvatarRenderJob.status == status)

    total = (await session.execute(count_stmt)).scalar() or 0
    data_stmt = data_stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(data_stmt)
    return list(result.scalars().unique().all()), total


async def list_personas(
    session: AsyncSession, niche: str | None = None
) -> list[AvatarPersona]:
    stmt = select(AvatarPersona).where(AvatarPersona.is_active == True)
    if niche:
        stmt = stmt.where(AvatarPersona.niche == niche)
    stmt = stmt.order_by(AvatarPersona.persona_name)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def list_voices(session: AsyncSession) -> list[VoiceProfile]:
    stmt = (
        select(VoiceProfile)
        .where(VoiceProfile.is_active == True)
        .order_by(VoiceProfile.voice_name)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def list_templates(
    session: AsyncSession, platform: str | None = None
) -> list[AvatarTemplate]:
    stmt = select(AvatarTemplate).where(AvatarTemplate.is_active == True)
    if platform:
        stmt = stmt.where(AvatarTemplate.platform == platform)
    stmt = stmt.order_by(AvatarTemplate.template_name)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_avatar_summary(session: AsyncSession) -> dict:
    personas = (await session.execute(select(func.count(AvatarPersona.id)).where(AvatarPersona.is_active == True))).scalar() or 0
    voices = (await session.execute(select(func.count(VoiceProfile.id)).where(VoiceProfile.is_active == True))).scalar() or 0
    templates = (await session.execute(select(func.count(AvatarTemplate.id)).where(AvatarTemplate.is_active == True))).scalar() or 0
    total_jobs = (await session.execute(select(func.count(AvatarRenderJob.id)))).scalar() or 0
    completed_jobs = (await session.execute(select(func.count(AvatarRenderJob.id)).where(AvatarRenderJob.status == "completed"))).scalar() or 0
    failed_jobs = (await session.execute(select(func.count(AvatarRenderJob.id)).where(AvatarRenderJob.status == "failed"))).scalar() or 0

    return {
        "active_personas": personas,
        "active_voices": voices,
        "active_templates": templates,
        "total_render_jobs": total_jobs,
        "completed_jobs": completed_jobs,
        "failed_jobs": failed_jobs,
    }

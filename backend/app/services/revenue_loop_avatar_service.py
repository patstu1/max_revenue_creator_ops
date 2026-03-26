"""Avatar render pipeline for revenue-loop ContentItems (draft -> video_url attachment)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.avatar import AvatarRenderJob, AvatarRenderOutput
from app.models.niche import Niche
from app.models.revenue_loop import ContentItem
from app.services import avatar_render_service
from app.services.feature_flags import get_flag
from app.services.provider_registry import get_provider_config

logger = structlog.get_logger()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def enqueue_avatar_renders_for_revenue_loop_drafts(
    session: AsyncSession,
    *,
    limit: int = 10,
) -> dict:
    """
    For revenue-loop drafts that don't have a video_url yet, create+submit an AvatarRenderJob.
    Links job->content_item via AvatarRenderJob.logs_json["content_item_id"].
    """
    if not await get_flag(session, "avatar_engine"):
        return {"skipped": True, "reason": "avatar_engine flag disabled"}

    avatar_cfg = await get_provider_config(session, "avatar")
    provider_name = (avatar_cfg.get("provider_name") or "heygen").strip().lower()

    stmt = (
        select(ContentItem)
        .where(ContentItem.status == "draft")
        .where(ContentItem.video_url.is_(None))
        .order_by(ContentItem.created_at.asc())
        .limit(limit)
    )
    items = (await session.execute(stmt)).scalars().all()
    created = 0
    submitted = 0
    skipped = 0

    for item in items:
        meta = dict(item.machine_meta or {})
        if meta.get("avatar_render_job_id"):
            skipped += 1
            continue

        niche_name = ""
        if item.account_id:
            acc = await session.get(Account, item.account_id)
            if acc and acc.niche_id:
                n = await session.get(Niche, acc.niche_id)
                niche_name = n.name if n else ""

        persona = await avatar_render_service.select_best_persona(
            session, niche=niche_name or "", platform=item.platform
        )
        voice = await avatar_render_service.select_best_voice(session, niche=niche_name or None)
        template = await avatar_render_service.select_best_template(
            session, platform=item.platform, niche=niche_name or None
        )

        # Prefer script_text; fallback to caption.
        script = (item.script_text or "").strip() or (item.caption or "").strip()
        if not script:
            meta["avatar_render_skipped_reason"] = "missing_script"
            item.machine_meta = meta
            skipped += 1
            continue

        job = await avatar_render_service.create_render_job(
            session,
            provider=provider_name,
            persona_id=persona.id if persona else None,
            voice_profile_id=voice.id if voice else None,
            avatar_template_id=template.id if template else None,
            render_mode="provider_script_mode",
            source_script=script,
        )
        # Link back to ContentItem for later syncing.
        job.logs_json = {**(job.logs_json or {}), "content_item_id": str(item.id), "created_at": _now()}
        await session.commit()

        meta["avatar_render_job_id"] = str(job.id)
        meta["avatar_render_provider"] = provider_name
        meta["avatar_render_status"] = "pending"
        item.machine_meta = meta
        created += 1
        await session.commit()

        try:
            await avatar_render_service.execute_render_job(session, job.id)
            meta = dict(item.machine_meta or {})
            meta["avatar_render_status"] = "submitted"
            item.machine_meta = meta
            submitted += 1
            await session.commit()
        except Exception as exc:
            meta = dict(item.machine_meta or {})
            meta["avatar_render_status"] = "failed"
            meta["avatar_render_error"] = str(exc)[:300]
            item.machine_meta = meta
            await session.commit()
            logger.warning("revenue_loop_avatar_submit_failed", content_id=str(item.id), error=str(exc))

    return {"ok": True, "considered": len(items), "created": created, "submitted": submitted, "skipped": skipped}


async def sync_completed_avatar_jobs_to_revenue_loop_content(session: AsyncSession, *, limit: int = 50) -> dict:
    """
    For completed AvatarRenderJobs linked to ContentItems, attach the provider video URL to ContentItem.video_url.
    """
    if not await get_flag(session, "avatar_engine"):
        return {"skipped": True, "reason": "avatar_engine flag disabled"}

    stmt = (
        select(AvatarRenderJob)
        .where(AvatarRenderJob.status == "completed")
        .order_by(AvatarRenderJob.completed_at.desc())
        .limit(limit)
    )
    jobs = (await session.execute(stmt)).scalars().all()
    updated = 0
    scanned = 0

    for job in jobs:
        scanned += 1
        logs = dict(job.logs_json or {})
        cid = logs.get("content_item_id")
        if not cid or logs.get("content_item_synced"):
            continue
        try:
            content_id = uuid.UUID(str(cid))
        except ValueError:
            continue

        item = await session.get(ContentItem, content_id)
        if item is None:
            logs["content_item_synced"] = True
            logs["content_item_synced_reason"] = "content_missing"
            job.logs_json = logs
            await session.commit()
            continue

        out_stmt = (
            select(AvatarRenderOutput)
            .where(AvatarRenderOutput.render_job_id == job.id)
            .order_by(AvatarRenderOutput.created_at.desc())
            .limit(1)
        )
        out = (await session.execute(out_stmt)).scalars().first()
        url = (out.raw_provider_url if out else None) or ""
        if not url:
            continue

        item.video_url = url[:2000]
        meta = dict(item.machine_meta or {})
        meta["avatar_render_status"] = "completed"
        meta["avatar_video_url"] = url[:2000]
        meta["avatar_render_completed_at"] = _now()
        item.machine_meta = meta

        logs["content_item_synced"] = True
        logs["content_item_synced_at"] = _now()
        job.logs_json = logs

        updated += 1
        await session.commit()

    return {"ok": True, "jobs_scanned": scanned, "content_items_updated": updated}


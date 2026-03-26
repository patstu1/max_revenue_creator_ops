from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services.ai_ops_advisor_service import build_ops_digest, get_last_digest
from app.services.feature_flags import get_flag
from app.services.ops_notification_service import send_digest_notifications

router = APIRouter(prefix="/ops/advisor", tags=["ops-advisor"])


@router.get("/last")
async def get_last_advisor_digest(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    last = await get_last_digest(session)
    return {"digest": last}


@router.get("/config")
async def get_advisor_config(
    _: User = Depends(require_role("owner", "admin", "operator", "viewer")),
):
    from app.config import settings

    return {
        "llm_configured": bool(settings.OPENAI_API_KEY),
        "llm_model": settings.OPENAI_MODEL if settings.OPENAI_API_KEY else None,
        "notify_email_configured": bool(settings.OPS_ADVISOR_NOTIFY_EMAIL),
        "webhook_configured": bool(settings.OPS_ALERT_WEBHOOK_URL),
        "digest_mode": settings.OPS_ADVISOR_DIGEST_MODE,
        "llm_enabled_setting": settings.OPS_ADVISOR_USE_LLM,
    }


@router.post("/run")
async def run_advisor_now(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin")),
    send_notifications: bool = True,
):
    """Build a fresh digest (metrics + rules + optional LLM) and optionally notify."""
    if not await get_flag(session, "ops_advisor"):
        return {"ok": False, "skipped": True, "reason": "ops_advisor flag disabled"}
    digest = await build_ops_digest(session)
    notifications = None
    if send_notifications:
        notifications = await send_digest_notifications(digest)
    return {"ok": True, "digest": digest, "notifications": notifications}

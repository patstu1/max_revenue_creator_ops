import asyncio

import structlog
from celery import shared_task

from app.database import AsyncSessionLocal
from app.services.ai_ops_advisor_service import build_ops_digest
from app.services.feature_flags import get_flag
from app.services.ops_notification_service import send_digest_notifications

logger = structlog.get_logger()
_TASK_LOOP: asyncio.AbstractEventLoop | None = None


def _run_async(coro):
    global _TASK_LOOP
    if _TASK_LOOP is None or _TASK_LOOP.is_closed():
        _TASK_LOOP = asyncio.new_event_loop()
        asyncio.set_event_loop(_TASK_LOOP)
    return _TASK_LOOP.run_until_complete(coro)


async def _run_digest_pipeline():
    async with AsyncSessionLocal() as session:
        if not await get_flag(session, "ops_advisor"):
            logger.info("ops_advisor_skipped", reason="feature flag disabled")
            return {"skipped": True, "reason": "ops_advisor flag disabled"}
        digest = await build_ops_digest(session)
    notifications = await send_digest_notifications(digest)
    return {"ok": True, "digest_keys": list(digest.keys()), "notifications": notifications}


@shared_task(name="ops_advisor.daily_digest", bind=True, max_retries=2)
def daily_digest_task(self):
    logger.info("ops_advisor_daily_digest_started")
    try:
        return _run_async(_run_digest_pipeline())
    except Exception as exc:
        logger.error("ops_advisor_daily_digest_failed", error=str(exc))
        raise self.retry(exc=exc)

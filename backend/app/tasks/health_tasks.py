import asyncio

import structlog

from app.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.services.account_health import recalculate_account_health
from app.services.feature_flags import get_flag

logger = structlog.get_logger()


@celery_app.task(name="health.recalculate_all", bind=True, max_retries=1)
def recalculate_all_health_task(self):
    return asyncio.run(_recalculate_all_health())


async def _recalculate_all_health():
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "health_monitoring")
        if not enabled:
            logger.info("health_recalc_skipped", reason="feature flag disabled")
            return {"skipped": True, "reason": "feature flag disabled"}
        events = await recalculate_account_health(session)
        logger.info("health_recalc_complete", updated_count=len(events))
        return {
            "updated_count": len(events),
            "event_ids": [str(e.id) for e in events],
        }

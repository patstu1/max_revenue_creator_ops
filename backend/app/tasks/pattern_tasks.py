import asyncio

import structlog

from app.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.services.feature_flags import get_flag
from app.services.pattern_extraction import (
    extract_patterns_from_trends,
    run_daily_winner_report,
)

logger = structlog.get_logger()


@celery_app.task(name="patterns.extract", bind=True, max_retries=2)
def extract_patterns_task(self, limit: int = 250):
    return asyncio.run(_extract_patterns(limit))


async def _extract_patterns(limit: int):
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "pattern_extraction")
        if not enabled:
            logger.info("pattern_extraction_skipped", reason="feature flag disabled")
            return {"skipped": True, "reason": "feature flag disabled"}

        result = await extract_patterns_from_trends(session, limit=limit)
        logger.info("pattern_extraction_complete", **result)
        return result


@celery_app.task(name="patterns.daily_winner_report", bind=True, max_retries=2)
def daily_winner_report_task(self):
    return asyncio.run(_daily_winner_report())


async def _daily_winner_report():
    async with AsyncSessionLocal() as session:
        report = await run_daily_winner_report(session)
        logger.info(
            "pattern_daily_winner_report_complete",
            winner_count=report["winner_count"],
            generated_at=report["generated_at"],
        )
        return report

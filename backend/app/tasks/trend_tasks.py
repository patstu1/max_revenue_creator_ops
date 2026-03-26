import asyncio
import uuid

import structlog

from app.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.services.feature_flags import get_flag
from app.services.trend_ingestion import ingest_all_active_sources, ingest_from_source

logger = structlog.get_logger()


@celery_app.task(name="trends.ingest_all", bind=True, max_retries=2)
def ingest_all_sources_task(self):
    return asyncio.run(_ingest_all())


async def _ingest_all():
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "trend_ingestion")
        if not enabled:
            logger.info("trend_ingestion_skipped", reason="feature flag disabled")
            return {"skipped": True, "reason": "feature flag disabled"}

        results = await ingest_all_active_sources(session)
        total_new = sum(r.get("new_items", 0) for r in results)
        total_dupes = sum(r.get("duplicates", 0) for r in results)
        logger.info(
            "trend_ingestion_batch_complete",
            sources=len(results),
            total_new=total_new,
            total_duplicates=total_dupes,
        )
        return {
            "sources_processed": len(results),
            "total_new_items": total_new,
            "total_duplicates": total_dupes,
            "details": results,
        }


@celery_app.task(name="trends.ingest_source", bind=True, max_retries=3)
def ingest_single_source_task(self, source_id: str):
    return asyncio.run(_ingest_single(source_id))


async def _ingest_single(source_id: str):
    async with AsyncSessionLocal() as session:
        result = await ingest_from_source(session, uuid.UUID(source_id))
        return result

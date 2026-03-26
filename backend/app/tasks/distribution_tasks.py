import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import structlog
from celery import shared_task

from app.database import AsyncSessionLocal
from app.services.distribution import auto_assign_content_to_queues, process_scheduled_jobs
from app.services.feature_flags import get_flag

logger = structlog.get_logger()


def _run_async(coro_fn):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, coro_fn())
                return future.result()
        return loop.run_until_complete(coro_fn())
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro_fn())
        finally:
            loop.close()


@shared_task(name="distribution.auto_assign", bind=True, max_retries=1)
def auto_assign_task(self):
    try:
        result = _run_async(_auto_assign)
        return result
    except Exception as exc:
        raise self.retry(exc=exc)


async def _auto_assign():
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "auto_publishing")
        if not enabled:
            logger.info("distribution_auto_assign_skipped", reason="feature flag disabled")
            return {"skipped": True, "reason": "auto_publishing flag disabled"}
        assignments = await auto_assign_content_to_queues(session)
        logger.info("distribution_auto_assign_complete", assigned_count=len(assignments))
        return {"assigned_count": len(assignments), "assignments": assignments}


@shared_task(name="distribution.process_scheduled", bind=True, max_retries=1)
def process_scheduled_task(self):
    try:
        result = _run_async(_process_scheduled)
        return result
    except Exception as exc:
        raise self.retry(exc=exc)


async def _process_scheduled():
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "auto_publishing")
        if not enabled:
            logger.info("distribution_process_scheduled_skipped", reason="feature flag disabled")
            return {"skipped": True, "reason": "auto_publishing flag disabled"}
        executed = await process_scheduled_jobs(session)
        logger.info("distribution_process_scheduled_complete", executed_count=len(executed))
        return {"executed_count": len(executed), "executed_job_ids": executed}

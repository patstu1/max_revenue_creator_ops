import asyncio

import structlog
from celery import shared_task

from app.database import AsyncSessionLocal
from app.services.feature_flags import get_flag
from app.services.optimization_engine import run_nightly_optimization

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


@shared_task(name="optimization.nightly_run", bind=True, max_retries=2, default_retry_delay=300)
def nightly_optimization_run(self):
    logger.info("optimization_nightly_task_started")
    try:
        result = _run_async(_run_optimization)
        logger.info("optimization_nightly_task_completed", recommendations=result.get("recommendations_count"))
        return result
    except Exception as exc:
        logger.error("optimization_nightly_task_failed", error=str(exc))
        raise self.retry(exc=exc)


async def _run_optimization() -> dict:
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "optimization_engine")
        if not enabled:
            logger.info("optimization_engine_disabled_skipping")
            return {"skipped": True, "reason": "optimization_engine feature flag disabled"}

        run = await run_nightly_optimization(session, run_type="nightly")
        return {
            "run_id": str(run.id),
            "run_type": run.run_type,
            "status": run.status,
            "recommendations_count": run.recommendations_count,
            "started_at": run.started_at.isoformat(),
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        }

import asyncio

import structlog
from celery import shared_task

from app.database import AsyncSessionLocal
from app.services.feature_flags import get_flag

logger = structlog.get_logger()


@shared_task(
    name="revenue.evaluate_split_tests",
    bind=True,
    max_retries=2,
    default_retry_delay=120,
)
def evaluate_split_tests_task(self):
    logger.info("split_test_evaluation_task_started")
    try:
        result = _run_async(_evaluate_split_tests)
        logger.info("split_test_evaluation_task_completed", result=result)
        return result
    except Exception as exc:
        logger.error("split_test_evaluation_task_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(
    name="revenue.offer_rotation_cycle",
    bind=True,
    max_retries=2,
    default_retry_delay=120,
)
def offer_rotation_cycle_task(self):
    logger.info("offer_rotation_cycle_task_started")
    try:
        result = _run_async(_run_offer_rotation)
        logger.info("offer_rotation_cycle_task_completed", result=result)
        return result
    except Exception as exc:
        logger.error("offer_rotation_cycle_task_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(
    name="revenue.analyze_posting_times",
    bind=True,
    max_retries=2,
    default_retry_delay=300,
)
def analyze_posting_times_task(self):
    logger.info("posting_time_analysis_task_started")
    try:
        result = _run_async(_run_posting_analysis)
        logger.info("posting_time_analysis_task_completed", result=result)
        return result
    except Exception as exc:
        logger.error("posting_time_analysis_task_failed", error=str(exc))
        raise self.retry(exc=exc)


async def _evaluate_split_tests() -> dict:
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "optimization_engine")
        if not enabled:
            return {"skipped": True, "reason": "optimization_engine feature flag disabled"}

        from app.services.split_test_engine import evaluate_all_running_tests

        results = await evaluate_all_running_tests(session)
        return {"tests_evaluated": len(results), "results": results}


async def _run_offer_rotation() -> dict:
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "optimization_engine")
        if not enabled:
            return {"skipped": True, "reason": "optimization_engine feature flag disabled"}

        from app.services.offer_rotation_engine import run_offer_rotation_cycle

        results = await run_offer_rotation_cycle(session)
        return {"rules_processed": len(results), "results": results}


async def _run_posting_analysis() -> dict:
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "optimization_engine")
        if not enabled:
            return {"skipped": True, "reason": "optimization_engine feature flag disabled"}

        from app.services.posting_time_optimizer import analyze_posting_times

        results = await analyze_posting_times(session)
        return {"accounts_processed": len(results), "results": results}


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

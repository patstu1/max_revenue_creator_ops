import asyncio

import structlog
from celery import shared_task

from app.services.intelligent_ops_cycle import run_intelligent_ops_cycle

logger = structlog.get_logger()


def _run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, coro)
                return future.result()
        return loop.run_until_complete(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


@shared_task(name="intelligent_ops.master_cycle", bind=True, max_retries=2)
def intelligent_ops_master_cycle_task(self):
    logger.info("intelligent_ops_master_cycle_task_started")
    try:
        return _run_async(run_intelligent_ops_cycle())
    except Exception as exc:
        logger.error("intelligent_ops_master_cycle_task_failed", error=str(exc))
        raise self.retry(exc=exc)

import asyncio

import structlog
from celery import shared_task

from app.services.intelligent_ops_cycle import run_intelligent_ops_cycle

logger = structlog.get_logger()
_TASK_LOOP: asyncio.AbstractEventLoop | None = None


def _run_async(coro):
    global _TASK_LOOP
    if _TASK_LOOP is None or _TASK_LOOP.is_closed():
        _TASK_LOOP = asyncio.new_event_loop()
        asyncio.set_event_loop(_TASK_LOOP)
    return _TASK_LOOP.run_until_complete(coro)


@shared_task(name="intelligent_ops.master_cycle", bind=True, max_retries=2)
def intelligent_ops_master_cycle_task(self):
    logger.info("intelligent_ops_master_cycle_task_started")
    try:
        return _run_async(run_intelligent_ops_cycle())
    except Exception as exc:
        logger.error("intelligent_ops_master_cycle_task_failed", error=str(exc))
        raise self.retry(exc=exc)

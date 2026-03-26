import asyncio

import structlog
from celery import shared_task

from app.database import AsyncSessionLocal
from app.services.revenue_orchestrator import run_revenue_cycle

logger = structlog.get_logger()
_TASK_LOOP: asyncio.AbstractEventLoop | None = None


def _run_async(coro):
    global _TASK_LOOP
    if _TASK_LOOP is None or _TASK_LOOP.is_closed():
        _TASK_LOOP = asyncio.new_event_loop()
        asyncio.set_event_loop(_TASK_LOOP)
    return _TASK_LOOP.run_until_complete(coro)


@shared_task(
    name="revenue.orchestrator_cycle",
    bind=True,
    max_retries=2,
    default_retry_delay=120,
)
def orchestrator_cycle_task(self):
    logger.info("revenue_orchestrator_task_started")
    try:

        async def _go():
            async with AsyncSessionLocal() as session:
                return await run_revenue_cycle(session)

        result = _run_async(_go())
        logger.info("revenue_orchestrator_task_completed", result=result)
        return result
    except Exception as exc:
        logger.error("revenue_orchestrator_task_failed", error=str(exc))
        raise self.retry(exc=exc)

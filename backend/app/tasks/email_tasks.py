import asyncio

import structlog
from celery import shared_task

from app.database import AsyncSessionLocal
from app.services.feature_flags import get_flag

logger = structlog.get_logger()


@shared_task(
    name="email.process_drip_sends",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
)
def process_drip_sends_task(self):
    logger.info("drip_send_task_started")
    try:
        result = _run_async(_process_drips)
        logger.info("drip_send_task_completed", result=result)
        return result
    except Exception as exc:
        logger.error("drip_send_task_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(
    name="email.rerank_multi_offers",
    bind=True,
    max_retries=1,
    default_retry_delay=120,
)
def rerank_multi_offers_task(self):
    logger.info("rerank_multi_offers_task_started")
    try:
        result = _run_async(_rerank_offers)
        logger.info("rerank_multi_offers_task_completed", result=result)
        return result
    except Exception as exc:
        logger.error("rerank_multi_offers_task_failed", error=str(exc))
        raise self.retry(exc=exc)


async def _process_drips() -> dict:
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "email_capture")
        if not enabled:
            return {"skipped": True, "reason": "email_capture feature flag disabled"}

        from app.services.email_capture_engine import process_drip_sends

        results = await process_drip_sends(session)
        return {"processed": len(results), "results": results}


async def _rerank_offers() -> dict:
    async with AsyncSessionLocal() as session:
        enabled = await get_flag(session, "offer_rotation")
        if not enabled:
            return {"skipped": True, "reason": "offer_rotation feature flag disabled"}

        from sqlalchemy import select
        from app.models.batch_generation import LandingPageOffer
        from sqlalchemy import func

        page_ids_stmt = select(
            func.distinct(LandingPageOffer.landing_page_id)
        ).limit(100)
        page_ids = (await session.execute(page_ids_stmt)).scalars().all()

        from app.services.multi_offer_engine import rerank_landing_page_offers

        reranked = 0
        for page_id in page_ids:
            try:
                await rerank_landing_page_offers(session, page_id)
                reranked += 1
            except Exception as e:
                logger.error(
                    "rerank_error",
                    landing_page_id=str(page_id),
                    error=str(e),
                )

        return {"pages_reranked": reranked}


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

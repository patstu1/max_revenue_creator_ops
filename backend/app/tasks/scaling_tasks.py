"""Celery tasks for Paid Ads, SMS, Fleet cloning, and LTV recalculation."""
import asyncio

import structlog
from celery import shared_task

logger = structlog.get_logger()
_TASK_LOOP: asyncio.AbstractEventLoop | None = None


def _run_async(coro):
    global _TASK_LOOP
    if _TASK_LOOP is None or _TASK_LOOP.is_closed():
        _TASK_LOOP = asyncio.new_event_loop()
        asyncio.set_event_loop(_TASK_LOOP)
    return _TASK_LOOP.run_until_complete(coro)


@shared_task(name="tasks.auto_manage_ad_campaigns", bind=True, max_retries=2, default_retry_delay=60)
def auto_manage_ad_campaigns(self):
    """Evaluate ROAS on all active ad campaigns and auto-scale/kill."""
    async def _inner():
        from app.database import async_session_factory
        from app.services.feature_flags import get_flag

        async with async_session_factory() as session:
            if not await get_flag(session, "paid_ads"):
                return {"skipped": "paid_ads flag disabled"}

            from app.services.paid_ads_engine import auto_manage_campaigns
            results = await auto_manage_campaigns(session)
            scaled = sum(1 for r in results if r.get("action_taken") == "budget_increased")
            killed = sum(1 for r in results if r.get("action_taken") == "campaign_paused")
            logger.info("ad_auto_manage_complete", total=len(results), scaled=scaled, killed=killed)
            return {"campaigns_evaluated": len(results), "scaled": scaled, "killed": killed}

    try:
        return _run_async(_inner())
    except Exception as exc:
        logger.error("auto_manage_ad_campaigns_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(name="tasks.process_sms_sequences", bind=True, max_retries=2, default_retry_delay=30)
def process_sms_sequences(self):
    """Process pending SMS sequence sends."""
    async def _inner():
        from app.database import async_session_factory
        from app.services.feature_flags import get_flag

        async with async_session_factory() as session:
            if not await get_flag(session, "sms_engine"):
                return {"skipped": "sms_engine flag disabled"}

            from app.services.sms_engine import process_sequence_sends
            result = await process_sequence_sends(session)
            logger.info("sms_sequences_processed", sent=result["sent"], errors=result["errors"])
            return result

    try:
        return _run_async(_inner())
    except Exception as exc:
        logger.error("process_sms_sequences_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(name="tasks.auto_clone_winners", bind=True, max_retries=1, default_retry_delay=120)
def auto_clone_winners(self):
    """Find organic winners and clone them across all active account fleets."""
    async def _inner():
        from app.database import async_session_factory
        from app.services.feature_flags import get_flag

        async with async_session_factory() as session:
            if not await get_flag(session, "account_fleet"):
                return {"skipped": "account_fleet flag disabled"}

            from app.services.fleet_engine import auto_clone_winners
            jobs = await auto_clone_winners(session)
            logger.info("auto_clone_complete", jobs_created=len(jobs))
            return {"jobs_created": len(jobs), "details": jobs}

    try:
        return _run_async(_inner())
    except Exception as exc:
        logger.error("auto_clone_winners_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(name="tasks.recalculate_ltv_cohorts", bind=True, max_retries=1, default_retry_delay=120)
def recalculate_ltv_cohorts(self):
    """Recalculate LTV cohort data for revenue intelligence."""
    async def _inner():
        from app.database import async_session_factory
        from app.services.feature_flags import get_flag

        async with async_session_factory() as session:
            if not await get_flag(session, "ltv_offers"):
                return {"skipped": "ltv_offers flag disabled"}

            from app.services.ltv_engine import compute_ltv_cohorts
            cohorts = await compute_ltv_cohorts(session)
            logger.info("ltv_cohorts_recalculated", cohorts=len(cohorts))
            return {"cohorts": len(cohorts)}

    try:
        return _run_async(_inner())
    except Exception as exc:
        logger.error("recalculate_ltv_cohorts_failed", error=str(exc))
        raise self.retry(exc=exc)

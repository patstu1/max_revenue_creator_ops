import asyncio
import structlog
from celery import shared_task
from datetime import datetime, timezone

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models.owned_distribution import EmailCampaign, PushCampaign
from app.services.feature_flags import get_flag
from app.services.owned_distribution_service import send_email_campaign, send_push_campaign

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


@shared_task(name="owned_distribution.process_scheduled", bind=True, max_retries=2)
def process_scheduled_owned_campaigns(self):
    async def _run():
        now = datetime.now(timezone.utc)
        async with AsyncSessionLocal() as session:
            if not await get_flag(session, "owned_distribution"):
                logger.info("owned_distribution_skipped_flag_off")
                return {"ok": True, "skipped": True}
            ec = (
                await session.execute(
                    select(EmailCampaign).where(
                        EmailCampaign.status == "scheduled",
                        EmailCampaign.scheduled_at.is_not(None),
                        EmailCampaign.scheduled_at <= now,
                    )
                )
            ).scalars().all()
            for c in ec:
                try:
                    await send_email_campaign(session, c.id)
                    logger.info("owned_email_campaign_sent", campaign_id=str(c.id))
                except Exception as e:
                    logger.error("owned_email_campaign_failed", campaign_id=str(c.id), error=str(e))

            pc = (
                await session.execute(
                    select(PushCampaign).where(
                        PushCampaign.status == "scheduled",
                        PushCampaign.scheduled_at.is_not(None),
                        PushCampaign.scheduled_at <= now,
                    )
                )
            ).scalars().all()
            for p in pc:
                try:
                    await send_push_campaign(session, p.id)
                    logger.info("owned_push_campaign_sent", campaign_id=str(p.id))
                except Exception as e:
                    logger.error("owned_push_campaign_failed", campaign_id=str(p.id), error=str(e))

            await session.commit()
        return {"ok": True}

    return _run_async(_run)

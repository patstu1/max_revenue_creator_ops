"""Celery tasks for Hook Intelligence, Psychology feedback, Avatar render polling, and Trend ingestion."""
import asyncio
import uuid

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


@shared_task(name="tasks.poll_avatar_render_jobs", bind=True, max_retries=3, default_retry_delay=30)
def poll_avatar_render_jobs(self):
    """Poll all submitted/rendering avatar render jobs for completion."""
    async def _inner():
        from app.database import async_session_factory
        from app.services.feature_flags import get_flag

        async with async_session_factory() as session:
            enabled = await get_flag(session, "avatar_engine")
            if not enabled:
                return {"skipped": "avatar_engine flag disabled"}

            from sqlalchemy import select
            from app.models.avatar import AvatarRenderJob
            from app.services.avatar_render_service import poll_render_status

            stmt = select(AvatarRenderJob).where(
                AvatarRenderJob.status.in_(["submitted", "rendering"])
            ).limit(50)
            result = await session.execute(stmt)
            jobs = result.scalars().all()

            polled = 0
            completed = 0
            for job in jobs:
                try:
                    updated = await poll_render_status(session, job.id)
                    polled += 1
                    if updated.status == "completed":
                        completed += 1
                except Exception as e:
                    logger.error("poll_render_error", job_id=str(job.id), error=str(e))

            # Attach completed avatar outputs back to revenue-loop ContentItems when linked via logs_json.
            try:
                from app.services.revenue_loop_avatar_service import sync_completed_avatar_jobs_to_revenue_loop_content

                synced = await sync_completed_avatar_jobs_to_revenue_loop_content(session, limit=50)
            except Exception as e:
                logger.error("revenue_loop_avatar_sync_failed", error=str(e))
                synced = {"ok": False, "error": str(e)}

            logger.info("avatar_render_poll_complete", polled=polled, completed=completed)
            return {"polled": polled, "completed": completed, "revenue_loop_sync": synced}

    try:
        return _run_async(_inner())
    except Exception as exc:
        logger.error("poll_avatar_render_jobs_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(name="tasks.run_watchlist_ingestion", bind=True, max_retries=2, default_retry_delay=60)
def run_watchlist_ingestion(self):
    """Run all active watchlists to ingest trends."""
    async def _inner():
        from app.database import async_session_factory
        from app.services.feature_flags import get_flag

        async with async_session_factory() as session:
            enabled = await get_flag(session, "watchlists")
            if not enabled:
                return {"skipped": "watchlists flag disabled"}

            from sqlalchemy import select
            from app.models.watchlist import Watchlist
            from app.services.trend_source_adapters import get_adapter
            from app.services.trend_score_engine import dedupe_trend_items
            from app.models.trend_item import TrendItem

            stmt = select(Watchlist).where(Watchlist.is_active == True)
            result = await session.execute(stmt)
            watchlists = result.scalars().all()

            total_saved = 0
            for wl in watchlists:
                all_items = []
                for platform in wl.platforms:
                    adapter = get_adapter(platform)
                    if adapter:
                        try:
                            items = await adapter.fetch_trends(session, keywords=wl.keywords, limit=20)
                            all_items.extend(items)
                        except Exception as e:
                            logger.error("watchlist_adapter_error", watchlist=str(wl.id), platform=platform, error=str(e))

                deduped = await dedupe_trend_items(session, all_items)
                saved = 0
                for item in deduped:
                    trend = TrendItem(id=uuid.uuid4(), **{k: v for k, v in item.items() if hasattr(TrendItem, k)})
                    session.add(trend)
                    saved += 1

                wl.last_run_results = {"items_found": len(all_items), "items_saved": saved}
                total_saved += saved

            await session.commit()
            logger.info("watchlist_ingestion_complete", watchlists=len(watchlists), total_saved=total_saved)
            return {"watchlists_processed": len(watchlists), "total_saved": total_saved}

    try:
        return _run_async(_inner())
    except Exception as exc:
        logger.error("run_watchlist_ingestion_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(name="tasks.update_hook_performance_scores", bind=True, max_retries=2, default_retry_delay=60)
def update_hook_performance_scores(self):
    """Recalculate hook performance scores from post metrics."""
    async def _inner():
        from app.database import async_session_factory
        from app.services.feature_flags import get_flag

        async with async_session_factory() as session:
            enabled = await get_flag(session, "hook_intelligence")
            if not enabled:
                return {"skipped": "hook_intelligence flag disabled"}

            from sqlalchemy import select, func
            from app.models.hook_template import HookPerformance
            from app.services.hook_service import _calculate_hook_score

            result = await session.execute(select(HookPerformance))
            perfs = result.scalars().all()

            updated = 0
            for perf in perfs:
                new_score = _calculate_hook_score(perf)
                if abs(perf.score - new_score) > 0.001:
                    perf.score = new_score
                    updated += 1

            await session.commit()
            logger.info("hook_performance_scores_updated", updated=updated, total=len(perfs))
            return {"updated": updated, "total": len(perfs)}

    try:
        return _run_async(_inner())
    except Exception as exc:
        logger.error("update_hook_performance_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(name="tasks.optimize_funnel_performance", bind=True, max_retries=1, default_retry_delay=120)
def optimize_funnel_performance(self):
    """Identify underperforming and high-performing funnels for action."""
    async def _inner():
        from app.database import async_session_factory
        from app.services.feature_flags import get_flag

        async with async_session_factory() as session:
            enabled = await get_flag(session, "funnel_engine")
            if not enabled:
                return {"skipped": "funnel_engine flag disabled"}

            from app.services.funnel_service import optimize_funnel_based_on_conversion
            recs = await optimize_funnel_based_on_conversion(session)
            logger.info("funnel_optimization_complete", recommendations=len(recs))
            return {"recommendations": len(recs), "details": recs}

    try:
        return _run_async(_inner())
    except Exception as exc:
        logger.error("optimize_funnel_performance_failed", error=str(exc))
        raise self.retry(exc=exc)

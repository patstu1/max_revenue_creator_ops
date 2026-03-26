"""Celery tasks: autonomous content → post → metrics → decisions → ads-ready."""

from __future__ import annotations

import structlog
from celery import shared_task

from app.database import SyncSessionLocal
from app.services import analytics_service, content_service, decision_service, posting_service

logger = structlog.get_logger()


@shared_task(name="revenue_loop.generate_and_store_content", bind=True, max_retries=2)
def generate_and_store_content_task(self, count: int = 3):
    platforms = ("instagram", "tiktok", "instagram")
    created = []
    try:
        with SyncSessionLocal() as session:
            for i in range(min(int(count), 10)):
                platform = platforms[i % len(platforms)]
                item = content_service.generate_content(session, platform=platform)
                created.append(str(item.id))
            session.commit()
        logger.info("revenue_loop_task_generate_done", count=len(created), ids=created)
        return {"ok": True, "created": created, "count": len(created)}
    except Exception as exc:
        logger.exception("revenue_loop_task_generate_failed", error=str(exc))
        raise self.retry(exc=exc, countdown=120)


@shared_task(name="revenue_loop.post_scheduled_content", bind=True, max_retries=2)
def post_scheduled_content_task(self):
    try:
        with SyncSessionLocal() as session:
            drafts = posting_service.fetch_next_drafts(session, limit=20)
            posted = []
            for item in drafts:
                posting_service.post_content(session, item)
                posted.append(str(item.id))
            session.commit()
        logger.info("revenue_loop_task_post_done", posted=len(posted))
        return {"ok": True, "posted": posted, "count": len(posted)}
    except Exception as exc:
        logger.exception("revenue_loop_task_post_failed", error=str(exc))
        raise self.retry(exc=exc, countdown=120)


@shared_task(name="revenue_loop.update_metrics", bind=True, max_retries=2)
def update_metrics_task(self):
    try:
        with SyncSessionLocal() as session:
            result = analytics_service.update_metrics_for_all_posted(session)
            session.commit()
        logger.info("revenue_loop_task_metrics_done", **result)
        return {"ok": True, **result}
    except Exception as exc:
        logger.exception("revenue_loop_task_metrics_failed", error=str(exc))
        raise self.retry(exc=exc, countdown=120)


@shared_task(name="revenue_loop.evaluate_all_content", bind=True, max_retries=2)
def evaluate_all_content_task(self):
    try:
        with SyncSessionLocal() as session:
            result = decision_service.evaluate_all_content(session)
            session.commit()
        logger.info("revenue_loop_task_evaluate_done", **result)
        return {"ok": True, **result}
    except Exception as exc:
        logger.exception("revenue_loop_task_evaluate_failed", error=str(exc))
        raise self.retry(exc=exc, countdown=120)


@shared_task(name="revenue_loop.promote_winners", bind=True, max_retries=2)
def promote_winners_task(self):
    try:
        with SyncSessionLocal() as session:
            result = decision_service.promote_winners(session)
            session.commit()
        logger.info("revenue_loop_task_promote_done", **result)
        return {"ok": True, **result}
    except Exception as exc:
        logger.exception("revenue_loop_task_promote_failed", error=str(exc))
        raise self.retry(exc=exc, countdown=120)

"""Celery tasks: autonomous content → post → metrics → decisions → ads-ready."""

from __future__ import annotations

import structlog
from celery import shared_task

from app.database import SyncSessionLocal
from app.config import settings
from app.services import (
    account_revenue_signals_service,
    analytics_service,
    content_service,
    decision_service,
    posting_service,
    revenue_intelligence_service,
    revenue_uplift_service,
    seasoning_scale_service,
)

logger = structlog.get_logger()


@shared_task(name="revenue_loop.generate_and_store_content", bind=True, max_retries=2)
def generate_and_store_content_task(self, count: int = 3):
    platforms = ("instagram", "tiktok", "instagram")
    created = []
    try:
        with SyncSessionLocal() as session:
            if settings.REVENUE_LOOP_SKIP_OPENAI_ON_GLOBAL_LOSS:
                gp = revenue_intelligence_service.global_loop_profit_cents(session)
                if gp < int(settings.REVENUE_LOOP_GLOBAL_LOSS_THRESHOLD_CENTS):
                    logger.info(
                        "revenue_loop_generate_skipped_global_loss",
                        global_profit_cents=gp,
                    )
                    return {
                        "ok": True,
                        "skipped": True,
                        "reason": "global_loss_guard",
                        "global_profit_cents": gp,
                    }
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


@shared_task(name="revenue_loop.seed_seasoning_drafts", bind=True, max_retries=2)
def seed_seasoning_drafts_task(self):
    try:
        with SyncSessionLocal() as session:
            result = seasoning_scale_service.seed_seasoning_drafts_for_warming_accounts(session)
            session.commit()
        logger.info("revenue_loop_task_seasoning_seed_done", **result)
        return {"ok": True, **result}
    except Exception as exc:
        logger.exception("revenue_loop_task_seasoning_seed_failed", error=str(exc))
        raise self.retry(exc=exc, countdown=120)


@shared_task(name="revenue_loop.post_scheduled_content", bind=True, max_retries=2)
def post_scheduled_content_task(self):
    try:
        with SyncSessionLocal() as session:
            retried = posting_service.fetch_publish_retry_candidates(session, limit=10)
            drafts = posting_service.fetch_next_drafts(session, limit=20)
            posted = []
            for item in drafts:
                posting_service.post_content(session, item)
                posted.append(str(item.id))
            session.commit()
        logger.info("revenue_loop_task_post_done", posted=len(posted), retried=len(retried))
        return {"ok": True, "posted": posted, "retried": len(retried), "count": len(posted)}
    except Exception as exc:
        logger.exception("revenue_loop_task_post_failed", error=str(exc))
        raise self.retry(exc=exc, countdown=120)


@shared_task(name="revenue_loop.update_metrics", bind=True, max_retries=2)
def update_metrics_task(self):
    try:
        with SyncSessionLocal() as session:
            result = analytics_service.update_metrics_for_all_posted(session)
            viral = seasoning_scale_service.detect_viral_and_enqueue_scale_clones(session)
            health = seasoning_scale_service.sync_account_health_from_revenue_loop(session)
            uplift = revenue_uplift_service.apply_offer_angle_scores(session)
            session.commit()
        merged = {**result, **viral, **health, **uplift}
        logger.info("revenue_loop_task_metrics_done", **merged)
        return {"ok": True, **merged}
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
            nudges = account_revenue_signals_service.apply_revenue_based_stage_nudges(session)
            session.commit()
        merged = {**result, **nudges}
        logger.info("revenue_loop_task_promote_done", **merged)
        return {"ok": True, **merged}
    except Exception as exc:
        logger.exception("revenue_loop_task_promote_failed", error=str(exc))
        raise self.retry(exc=exc, countdown=120)

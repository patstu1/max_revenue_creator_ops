from celery import Celery
from celery.schedules import crontab
from celery.signals import task_failure
import json

import structlog

from app.config import settings
from app.metrics_business import CELERY_TASK_DLQ_DEPTH, CELERY_TASK_DLQ_TOTAL

logger = structlog.get_logger()

celery_app = Celery(
    "creator_ops",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

TASK_ROUTES = {
    # Generation / asset prep
    "revenue_loop.generate_and_store_content": {"queue": settings.CELERY_QUEUE_GENERATION},
    "revenue_loop.seed_seasoning_drafts": {"queue": settings.CELERY_QUEUE_GENERATION},
    "revenue_loop.enqueue_avatar_renders": {"queue": settings.CELERY_QUEUE_GENERATION},
    "revenue_loop.sync_avatar_outputs": {"queue": settings.CELERY_QUEUE_GENERATION},
    "media.*": {"queue": settings.CELERY_QUEUE_GENERATION},
    # Publishing / distribution execution
    "revenue_loop.post_scheduled_content": {"queue": settings.CELERY_QUEUE_PUBLISHING},
    "distribution.*": {"queue": settings.CELERY_QUEUE_PUBLISHING},
    "owned_distribution.*": {"queue": settings.CELERY_QUEUE_PUBLISHING},
    # Critical financial and revenue intelligence loops
    "revenue.dashboard_rollup": {"queue": settings.CELERY_QUEUE_CRITICAL_FINANCIAL_EVENTS},
    "revenue.orchestrator_cycle": {"queue": settings.CELERY_QUEUE_CRITICAL_FINANCIAL_EVENTS},
    "revenue.check_affiliate_fatigue": {"queue": settings.CELERY_QUEUE_CRITICAL_FINANCIAL_EVENTS},
    "revenue.offer_rotation_cycle": {"queue": settings.CELERY_QUEUE_CRITICAL_FINANCIAL_EVENTS},
    "revenue.evaluate_split_tests": {"queue": settings.CELERY_QUEUE_CRITICAL_FINANCIAL_EVENTS},
    "revenue.auto_promote_winners": {"queue": settings.CELERY_QUEUE_CRITICAL_FINANCIAL_EVENTS},
    # Intelligence / optimization
    "trends.*": {"queue": settings.CELERY_QUEUE_INTELLIGENCE},
    "patterns.*": {"queue": settings.CELERY_QUEUE_INTELLIGENCE},
    "optimization.*": {"queue": settings.CELERY_QUEUE_INTELLIGENCE},
    "intelligent_ops.*": {"queue": settings.CELERY_QUEUE_INTELLIGENCE},
    "ops_advisor.*": {"queue": settings.CELERY_QUEUE_INTELLIGENCE},
    "tasks.run_watchlist_ingestion": {"queue": settings.CELERY_QUEUE_INTELLIGENCE},
    "tasks.update_hook_performance_scores": {"queue": settings.CELERY_QUEUE_INTELLIGENCE},
    "tasks.optimize_funnel_performance": {"queue": settings.CELERY_QUEUE_INTELLIGENCE},
}

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_queue=settings.CELERY_DEFAULT_QUEUE,
    task_routes=TASK_ROUTES,
    imports=(
        "app.tasks.trend_tasks",
        "app.tasks.pattern_tasks",
        "app.tasks.media_tasks",
        "app.tasks.health_tasks",
        "app.tasks.distribution_tasks",
        "app.tasks.optimization_tasks",
        "app.tasks.revenue_tasks",
        "app.tasks.revenue_automation_tasks",
        "app.tasks.email_tasks",
        "app.tasks.intelligence_tasks",
        "app.tasks.scaling_tasks",
        "app.tasks.revenue_orchestrator_tasks",
        "app.tasks.owned_distribution_tasks",
        "app.tasks.intelligent_ops_tasks",
        "app.tasks.ai_ops_advisor_tasks",
        "app.tasks.revenue_loop_tasks",
        "app.tasks.revenue_loop_avatar_tasks",
    ),
    beat_schedule={
        "ingest-trends-every-2h": {
            "task": "trends.ingest_all",
            "schedule": 7200.0,
        },
        "extract-patterns-every-3h": {
            "task": "patterns.extract",
            "schedule": 10800.0,
            "args": (250,),
        },
        "pattern-daily-winner-report": {
            "task": "patterns.daily_winner_report",
            "schedule": crontab(hour=2, minute=15),
        },
        "health-recalculate-nightly": {
            "task": "health.recalculate_all",
            "schedule": crontab(hour=3, minute=0),
        },
        "distribution-auto-assign-every-30m": {
            "task": "distribution.auto_assign",
            "schedule": 1800.0,
        },
        "distribution-process-scheduled-every-5m": {
            "task": "distribution.process_scheduled",
            "schedule": 300.0,
        },
        "optimization-nightly": {
            "task": "optimization.nightly_run",
            "schedule": crontab(hour=4, minute=0),
        },
        "split-test-evaluate-every-1h": {
            "task": "revenue.evaluate_split_tests",
            "schedule": 3600.0,
        },
        "offer-rotation-every-6h": {
            "task": "revenue.offer_rotation_cycle",
            "schedule": 21600.0,
        },
        "posting-time-analysis-weekly": {
            "task": "revenue.analyze_posting_times",
            "schedule": crontab(hour=5, minute=0, day_of_week=1),
        },
        "drip-sends-every-5m": {
            "task": "email.process_drip_sends",
            "schedule": 300.0,
        },
        "rerank-multi-offers-every-6h": {
            "task": "email.rerank_multi_offers",
            "schedule": 21600.0,
        },
        "poll-avatar-renders-every-2m": {
            "task": "tasks.poll_avatar_render_jobs",
            "schedule": 120.0,
        },
        "watchlist-ingestion-every-2h": {
            "task": "tasks.run_watchlist_ingestion",
            "schedule": 7200.0,
        },
        "hook-performance-scoring-daily": {
            "task": "tasks.update_hook_performance_scores",
            "schedule": crontab(hour=3, minute=30),
        },
        "funnel-optimization-daily": {
            "task": "tasks.optimize_funnel_performance",
            "schedule": crontab(hour=4, minute=30),
        },
        "ad-roas-check-every-4h": {
            "task": "tasks.auto_manage_ad_campaigns",
            "schedule": 14400.0,
        },
        "sms-sequences-every-5m": {
            "task": "tasks.process_sms_sequences",
            "schedule": 300.0,
        },
        "auto-clone-winners-every-6h": {
            "task": "tasks.auto_clone_winners",
            "schedule": 21600.0,
        },
        "ltv-cohort-recalc-daily": {
            "task": "tasks.recalculate_ltv_cohorts",
            "schedule": crontab(hour=5, minute=30),
        },
        "auto-promote-winners-every-4h": {
            "task": "revenue.auto_promote_winners",
            "schedule": 14400.0,
        },
        "revenue-dashboard-rollup-every-5m": {
            "task": "revenue.dashboard_rollup",
            "schedule": 300.0,
        },
        "affiliate-fatigue-check-every-6h": {
            "task": "revenue.check_affiliate_fatigue",
            "schedule": 21600.0,
        },
        "revenue-orchestrator-every-10m": {
            "task": "revenue.orchestrator_cycle",
            "schedule": 600.0,
        },
        "owned-distribution-scheduled-every-1m": {
            "task": "owned_distribution.process_scheduled",
            "schedule": 60.0,
        },
        "intelligent-ops-master-every-15m": {
            "task": "intelligent_ops.master_cycle",
            "schedule": 900.0,
        },
        "ops-advisor-daily-digest": {
            "task": "ops_advisor.daily_digest",
            "schedule": crontab(hour=7, minute=30),
        },
        # Autonomous revenue loop (content → post → metrics → decide → ads-ready)
        # Avatar render pipeline (draft -> avatar video -> attach URL to ContentItem for Buffer)
        "revenue-loop-enqueue-avatar-renders-every-10m": {
            "task": "revenue_loop.enqueue_avatar_renders",
            "schedule": 600.0,
            "kwargs": {"limit": 10},
        },
        "revenue-loop-sync-avatar-outputs-every-10m": {
            "task": "revenue_loop.sync_avatar_outputs",
            "schedule": 600.0,
            "kwargs": {"limit": 50},
        },
        "revenue-loop-generate-daily": {
            "task": "revenue_loop.generate_and_store_content",
            "schedule": crontab(hour=6, minute=0),
            "kwargs": {"count": 3},
        },
        "revenue-loop-seed-seasoning-daily": {
            "task": "revenue_loop.seed_seasoning_drafts",
            "schedule": crontab(hour=6, minute=20),
        },
        "revenue-loop-post-every-2h": {
            "task": "revenue_loop.post_scheduled_content",
            "schedule": 7200.0,
        },
        "revenue-loop-metrics-every-4h": {
            "task": "revenue_loop.update_metrics",
            "schedule": 14400.0,
        },
        "revenue-loop-evaluate-every-6h": {
            "task": "revenue_loop.evaluate_all_content",
            "schedule": crontab(minute=0, hour="*/6"),
        },
        "revenue-loop-promote-every-6h": {
            "task": "revenue_loop.promote_winners",
            "schedule": crontab(minute=15, hour="*/6"),
        },
    },
)

celery_app.autodiscover_tasks(["app.tasks"])


@task_failure.connect
def _capture_task_failure_to_dlq(sender=None, task_id=None, exception=None, args=None, kwargs=None, einfo=None, **_):
    if not settings.CELERY_DLQ_ENABLED:
        return
    payload = {
        "task": getattr(sender, "name", "unknown"),
        "task_id": task_id,
        "exception": str(exception)[:1000] if exception else None,
        "args": list(args or []),
        "kwargs": kwargs or {},
        "traceback": str(einfo)[:4000] if einfo else None,
    }
    try:
        import redis

        r = redis.Redis.from_url(settings.celery_broker_url)
        r.lpush(settings.CELERY_DLQ_KEY, json.dumps(payload, default=str))
        r.ltrim(settings.CELERY_DLQ_KEY, 0, max(0, int(settings.CELERY_DLQ_MAXLEN) - 1))
        depth = r.llen(settings.CELERY_DLQ_KEY)
        CELERY_TASK_DLQ_DEPTH.set(int(depth))
        CELERY_TASK_DLQ_TOTAL.labels(task=payload["task"]).inc()
    except Exception as exc:
        logger.warning("celery_dlq_capture_failed", error=str(exc), task=payload["task"])
        return
    logger.error("celery_task_dead_lettered", **payload)

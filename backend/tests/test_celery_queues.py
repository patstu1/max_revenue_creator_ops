from app.celery_app import TASK_ROUTES, celery_app
from app.config import settings


def test_celery_default_queue_configured() -> None:
    assert celery_app.conf.task_default_queue == settings.CELERY_DEFAULT_QUEUE


def test_celery_routes_cover_core_revenue_loop_tasks() -> None:
    assert TASK_ROUTES["revenue_loop.generate_and_store_content"]["queue"] == settings.CELERY_QUEUE_GENERATION
    assert TASK_ROUTES["revenue_loop.post_scheduled_content"]["queue"] == settings.CELERY_QUEUE_PUBLISHING
    assert TASK_ROUTES["revenue.dashboard_rollup"]["queue"] == settings.CELERY_QUEUE_CRITICAL_FINANCIAL_EVENTS

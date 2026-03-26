"""Celery tasks: revenue-loop avatar render enqueue + sync."""

from __future__ import annotations

import asyncio

import structlog
from celery import shared_task

from app.database import AsyncSessionLocal
from app.services.revenue_loop_avatar_service import (
    enqueue_avatar_renders_for_revenue_loop_drafts,
    sync_completed_avatar_jobs_to_revenue_loop_content,
)

logger = structlog.get_logger()


@shared_task(name="revenue_loop.enqueue_avatar_renders", bind=True, max_retries=2, default_retry_delay=60)
def enqueue_avatar_renders_task(self, limit: int = 10):
    async def _inner():
        async with AsyncSessionLocal() as session:
            return await enqueue_avatar_renders_for_revenue_loop_drafts(session, limit=limit)

    try:
        return asyncio.run(_inner())
    except Exception as exc:
        logger.error("enqueue_avatar_renders_failed", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(name="revenue_loop.sync_avatar_outputs", bind=True, max_retries=2, default_retry_delay=60)
def sync_avatar_outputs_task(self, limit: int = 50):
    async def _inner():
        async with AsyncSessionLocal() as session:
            return await sync_completed_avatar_jobs_to_revenue_loop_content(session, limit=limit)

    try:
        return asyncio.run(_inner())
    except Exception as exc:
        logger.error("sync_avatar_outputs_failed", error=str(exc))
        raise self.retry(exc=exc)


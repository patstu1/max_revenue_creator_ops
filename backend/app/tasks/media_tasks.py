import asyncio
import uuid

import structlog

from app.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.services.media_pipeline import render_media_asset

logger = structlog.get_logger()


@celery_app.task(name="media.render_asset", bind=True, max_retries=1)
def render_media_asset_task(self, asset_id: str):
    return asyncio.run(_render(asset_id, rerender=False))


@celery_app.task(name="media.rerender_asset", bind=True, max_retries=1)
def rerender_media_asset_task(self, asset_id: str):
    return asyncio.run(_render(asset_id, rerender=True))


async def _render(asset_id: str, rerender: bool):
    async with AsyncSessionLocal() as session:
        try:
            asset = await render_media_asset(
                session,
                asset_id=uuid.UUID(asset_id),
                rerender=rerender,
            )
            logger.info(
                "media_render_complete",
                asset_id=asset_id,
                rerender=rerender,
                status=asset.status,
                qc_status=asset.qc_status,
                file_path=asset.file_path,
                version=asset.version,
            )
            return {
                "asset_id": asset_id,
                "status": asset.status,
                "qc_status": asset.qc_status,
                "file_path": asset.file_path,
                "version": asset.version,
            }
        except Exception as exc:
            logger.error(
                "media_render_failed",
                asset_id=asset_id,
                rerender=rerender,
                error=str(exc),
            )
            raise

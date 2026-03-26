import hashlib
import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.trend_item import TrendItem
from app.models.trend_source import TrendSource
from app.services.trend_adapters import get_adapter
from app.services.trend_adapters.base import NormalizedTrendItem

logger = structlog.get_logger()


def compute_dedupe_hash(source_id: uuid.UUID, item: NormalizedTrendItem) -> str:
    parts = [str(source_id)]
    if item.external_id:
        parts.append(item.external_id)
    elif item.url:
        parts.append(item.url)
    else:
        parts.append(item.title.lower().strip())
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def compute_freshness_score(discovered_at: datetime) -> float:
    now = datetime.now(timezone.utc)
    age_hours = (now - discovered_at).total_seconds() / 3600
    if age_hours < 1:
        return 1.0
    if age_hours < 6:
        return 0.9
    if age_hours < 24:
        return 0.7
    if age_hours < 72:
        return 0.4
    if age_hours < 168:
        return 0.2
    return 0.1


async def ingest_from_source(session: AsyncSession, source_id: uuid.UUID) -> dict:
    stmt = select(TrendSource).where(TrendSource.id == source_id)
    result = await session.execute(stmt)
    source = result.scalar_one_or_none()

    if source is None:
        return {"error": "Source not found", "new_items": 0, "duplicates": 0}

    if not source.is_active:
        return {"error": "Source is disabled", "new_items": 0, "duplicates": 0}

    adapter_type = source.config.get("adapter", source.source_type)

    try:
        adapter = get_adapter(adapter_type)
    except ValueError as e:
        logger.error("adapter_not_found", source_id=str(source_id), error=str(e))
        return {"error": str(e), "new_items": 0, "duplicates": 0}

    config = dict(source.config)
    if source.url:
        config.setdefault("url", source.url)

    try:
        raw_items = await adapter.fetch(config)
    except Exception as e:
        logger.error(
            "adapter_fetch_failed",
            source_id=str(source_id),
            adapter=adapter_type,
            error=str(e),
        )
        return {"error": f"Fetch failed: {str(e)}", "new_items": 0, "duplicates": 0}

    new_count = 0
    dupe_count = 0
    now = datetime.now(timezone.utc)

    for item in raw_items:
        dedupe_hash = compute_dedupe_hash(source.id, item)

        existing = await session.execute(
            select(TrendItem.id).where(TrendItem.dedupe_hash == dedupe_hash)
        )
        if existing.scalar_one_or_none() is not None:
            dupe_count += 1
            continue

        freshness = compute_freshness_score(now)

        trend_item = TrendItem(
            source_id=source.id,
            platform_id=source.platform_id,
            title=item.title,
            description=item.description,
            url=item.url,
            external_id=item.external_id,
            trending_score=item.trending_score,
            freshness_score=freshness,
            extra_data=item.extra_data,
            tags=item.tags,
            dedupe_hash=dedupe_hash,
            discovered_at=now,
        )
        session.add(trend_item)
        new_count += 1

    source.last_ingested_at = now
    await session.commit()

    logger.info(
        "ingestion_complete",
        source_id=str(source_id),
        source_name=source.name,
        adapter=adapter_type,
        new_items=new_count,
        duplicates=dupe_count,
        total_fetched=len(raw_items),
    )

    return {
        "source_id": str(source.id),
        "source_name": source.name,
        "adapter": adapter_type,
        "new_items": new_count,
        "duplicates": dupe_count,
        "total_fetched": len(raw_items),
    }


async def ingest_all_active_sources(session: AsyncSession) -> list[dict]:
    stmt = select(TrendSource).where(TrendSource.is_active == True)
    result = await session.execute(stmt)
    sources = result.scalars().all()

    results = []
    for source in sources:
        try:
            r = await ingest_from_source(session, source.id)
            results.append(r)
        except Exception as e:
            logger.error("source_ingestion_error", source_id=str(source.id), error=str(e))
            results.append({"source_id": str(source.id), "error": str(e), "new_items": 0})

    return results

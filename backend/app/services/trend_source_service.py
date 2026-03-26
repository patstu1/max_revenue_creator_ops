import uuid

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.trend_source import TrendSource
from app.models.trend_item import TrendItem


async def list_sources(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    is_active: bool | None = None,
) -> tuple[list[TrendSource], int]:
    count_stmt = select(func.count(TrendSource.id))
    data_stmt = select(TrendSource).order_by(desc(TrendSource.created_at))

    if is_active is not None:
        count_stmt = count_stmt.where(TrendSource.is_active == is_active)
        data_stmt = data_stmt.where(TrendSource.is_active == is_active)

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    result = await session.execute(data_stmt.offset(offset).limit(per_page))
    return result.scalars().all(), total


async def get_source(session: AsyncSession, source_id: uuid.UUID) -> TrendSource | None:
    stmt = select(TrendSource).where(TrendSource.id == source_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def create_source(session: AsyncSession, data: dict) -> TrendSource:
    source = TrendSource(**data)
    session.add(source)
    await session.commit()
    await session.refresh(source)
    return source


async def update_source(
    session: AsyncSession, source_id: uuid.UUID, data: dict
) -> TrendSource | None:
    source = await get_source(session, source_id)
    if source is None:
        return None
    for key, value in data.items():
        if value is not None and hasattr(source, key):
            setattr(source, key, value)
    await session.commit()
    await session.refresh(source)
    return source


async def delete_source(session: AsyncSession, source_id: uuid.UUID) -> bool:
    source = await get_source(session, source_id)
    if source is None:
        return False
    await session.delete(source)
    await session.commit()
    return True


async def get_source_item_count(session: AsyncSession, source_id: uuid.UUID) -> int:
    stmt = select(func.count(TrendItem.id)).where(TrendItem.source_id == source_id)
    result = await session.execute(stmt)
    return result.scalar() or 0

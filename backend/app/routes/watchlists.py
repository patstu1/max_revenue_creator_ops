import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.models.watchlist import Watchlist
from app.services import audit_service

router = APIRouter(prefix="/watchlists", tags=["watchlists"])


@router.get("")
async def list_watchlists(
    watchlist_type: Optional[str] = Query(None),
    active_only: bool = Query(True),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    stmt = select(Watchlist).order_by(desc(Watchlist.created_at))
    if watchlist_type:
        stmt = stmt.where(Watchlist.watchlist_type == watchlist_type)
    if active_only:
        stmt = stmt.where(Watchlist.is_active == True)
    result = await session.execute(stmt)
    items = result.scalars().all()
    return [
        {
            "id": str(w.id),
            "name": w.name,
            "watchlist_type": w.watchlist_type,
            "keywords": w.keywords,
            "niches": w.niches,
            "platforms": w.platforms,
            "is_active": w.is_active,
            "schedule_interval_minutes": w.schedule_interval_minutes,
            "last_run_results": w.last_run_results,
        }
        for w in items
    ]


@router.post("", status_code=201)
async def create_watchlist(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    watchlist = Watchlist(
        id=uuid.uuid4(),
        name=data["name"],
        watchlist_type=data.get("watchlist_type", "keyword"),
        keywords=data.get("keywords", []),
        niches=data.get("niches", []),
        platforms=data.get("platforms", []),
        is_active=True,
        schedule_interval_minutes=data.get("schedule_interval_minutes", 120),
        config=data.get("config", {}),
        created_by_id=current_user.id,
    )
    session.add(watchlist)
    await session.commit()
    await session.refresh(watchlist)

    await audit_service.write_audit_log(
        session, action="create_watchlist", resource_type="watchlist",
        resource_id=str(watchlist.id), user_id=current_user.id,
        details={"name": watchlist.name, "type": watchlist.watchlist_type},
    )
    return {"id": str(watchlist.id), "name": watchlist.name}


@router.put("/{watchlist_id}")
async def update_watchlist(
    watchlist_id: uuid.UUID,
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    result = await session.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    watchlist = result.scalar_one_or_none()
    if not watchlist:
        raise HTTPException(404, "Watchlist not found")

    for field in ["name", "keywords", "niches", "platforms", "is_active", "schedule_interval_minutes", "config"]:
        if field in data:
            setattr(watchlist, field, data[field])

    await session.commit()
    await session.refresh(watchlist)
    return {"id": str(watchlist.id), "name": watchlist.name, "is_active": watchlist.is_active}


@router.delete("/{watchlist_id}")
async def delete_watchlist(
    watchlist_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    result = await session.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    watchlist = result.scalar_one_or_none()
    if not watchlist:
        raise HTTPException(404, "Watchlist not found")

    watchlist.is_active = False
    await session.commit()
    return {"deleted": True, "id": str(watchlist_id)}


@router.post("/{watchlist_id}/run")
async def run_watchlist(
    watchlist_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    result = await session.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    watchlist = result.scalar_one_or_none()
    if not watchlist:
        raise HTTPException(404, "Watchlist not found")

    from app.services.trend_source_adapters import get_adapter
    from app.services.trend_score_engine import dedupe_trend_items

    all_items = []
    for platform in watchlist.platforms:
        adapter = get_adapter(platform)
        if adapter:
            items = await adapter.fetch_trends(session, keywords=watchlist.keywords, limit=20)
            all_items.extend(items)

    deduped = await dedupe_trend_items(session, all_items)

    from app.models.trend_item import TrendItem
    saved = 0
    for item in deduped:
        trend = TrendItem(id=uuid.uuid4(), **{k: v for k, v in item.items() if hasattr(TrendItem, k)})
        session.add(trend)
        saved += 1

    watchlist.last_run_results = {"items_found": len(all_items), "items_saved": saved}
    await session.commit()

    await audit_service.write_audit_log(
        session, action="run_watchlist", resource_type="watchlist",
        resource_id=str(watchlist_id), user_id=current_user.id,
        details={"items_found": len(all_items), "items_saved": saved},
    )
    return {"watchlist_id": str(watchlist_id), "items_found": len(all_items), "items_saved": saved}

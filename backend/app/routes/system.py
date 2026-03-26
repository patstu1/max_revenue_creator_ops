from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db, require_role
from app.event_schemas.registry import (
    get_registry_version,
    get_schema_json,
    list_registered_events,
)
from app.models.user import User
from app.redis_client import redis_client

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/event-schemas")
async def list_event_schema_registry(
    current_user: User = Depends(get_current_user),
):
    """Registered JSON Schema event types (for integrations and CI contract checks)."""
    return {
        "registry_version": get_registry_version(),
        "events": list_registered_events(),
    }


@router.get("/event-schemas/detail")
async def get_event_schema_detail(
    name: str = Query(..., min_length=3, description="Event name, e.g. creator_ops.stripe.webhook_envelope"),
    current_user: User = Depends(get_current_user),
):
    schema = get_schema_json(name)
    if schema is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown event schema")
    return schema


@router.get("/status")
async def system_status(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    checks = {}
    try:
        await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = str(e)

    try:
        await redis_client.ping()
        checks["redis"] = "ok"
    except Exception as e:
        checks["redis"] = str(e)

    all_ok = all(v == "ok" for v in checks.values())
    return {
        "status": "operational" if all_ok else "degraded",
        "checks": checks,
    }


@router.post("/seed/intelligence", status_code=200)
async def seed_intelligence_data(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    from app.seeds.hook_psychology_seeds import seed_all
    result = await seed_all(session)
    return {"message": "Seed data created", **result}

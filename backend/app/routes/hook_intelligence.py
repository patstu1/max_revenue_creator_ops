import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import audit_service, hook_service

router = APIRouter(prefix="/hook-intelligence", tags=["hook-intelligence"])


@router.get("/hooks")
async def list_hooks(
    niche: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "content_manager")),
):
    if niche:
        hooks = await hook_service.get_hooks_by_niche(session, niche)
    else:
        from sqlalchemy import select
        from app.models.hook_template import HookTemplate
        result = await session.execute(select(HookTemplate).where(HookTemplate.is_active == True).limit(200))
        hooks = list(result.scalars().all())

    return [
        {
            "id": str(h.id),
            "niche": h.niche,
            "hook_text": h.hook_text,
            "emotion_type": h.emotion_type,
            "intent_level": h.intent_level,
            "is_active": h.is_active,
            "usage_count": h.usage_count,
            "tags": h.tags,
        }
        for h in hooks
    ]


@router.post("/hooks", status_code=201)
async def create_hook(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "content_manager")),
):
    hook = await hook_service.create_hook_template(
        session,
        niche=data["niche"],
        hook_text=data["hook_text"],
        emotion_type=data.get("emotion_type", "curiosity"),
        intent_level=data.get("intent_level", 0.5),
        tags=data.get("tags", []),
    )
    await audit_service.write_audit_log(
        session, action="create_hook_template", resource_type="hook_template",
        resource_id=str(hook.id), user_id=current_user.id,
        details={"niche": hook.niche},
    )
    return {"id": str(hook.id), "niche": hook.niche, "hook_text": hook.hook_text}


@router.get("/hooks/random")
async def random_hooks(
    niche: str = Query(...),
    limit: int = Query(5, ge=1, le=20),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "content_manager")),
):
    hooks = await hook_service.get_random_hooks(session, niche, limit)
    return [{"id": str(h.id), "hook_text": h.hook_text, "emotion_type": h.emotion_type} for h in hooks]


@router.get("/hooks/ranked")
async def ranked_hooks(
    niche: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await hook_service.rank_hooks_by_performance(session, niche, limit)


@router.post("/hooks/{hook_id}/variations")
async def generate_variations(
    hook_id: uuid.UUID,
    count: int = Query(10, ge=1, le=15),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "content_manager")),
):
    from sqlalchemy import select
    from app.models.hook_template import HookTemplate
    result = await session.execute(select(HookTemplate).where(HookTemplate.id == hook_id))
    hook = result.scalar_one_or_none()
    if not hook:
        from fastapi import HTTPException
        raise HTTPException(404, "Hook not found")

    variations = hook_service.expand_hook_variations(hook.hook_text, count)
    return {"hook_id": str(hook_id), "original": hook.hook_text, "variations": variations}


@router.post("/hooks/{hook_id}/performance")
async def update_performance(
    hook_id: uuid.UUID,
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    perf = await hook_service.update_hook_performance(
        session,
        hook_id=hook_id,
        views=data.get("views", 0),
        retention=data.get("retention", 0),
        ctr=data.get("ctr", 0),
        conversions=data.get("conversions", 0),
        revenue=data.get("revenue", 0),
    )
    return {"hook_id": str(hook_id), "score": perf.score, "sample_size": perf.sample_size}


@router.get("/summary")
async def hook_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await hook_service.get_hook_summary(session)

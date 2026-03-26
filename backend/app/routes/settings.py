import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import audit_service, feature_flags, provider_registry, settings_service
from app.schemas.system_setting import (
    SystemSettingCreate,
    SystemSettingListResponse,
    SystemSettingResponse,
    SystemSettingUpdate,
)

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/providers/schema")
async def get_providers_schema(
    current_user: User = Depends(require_role("owner", "admin")),
):
    schema = provider_registry.get_provider_schema()
    return {"providers": schema}


@router.get("/providers/status")
async def get_all_provider_statuses(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    statuses = {}
    for name in provider_registry.PROVIDER_REGISTRY:
        statuses[name] = await provider_registry.get_provider_status(session, name)
    return {"statuses": statuses}


@router.post("/providers/initialize")
async def initialize_providers(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    count = await provider_registry.initialize_provider_defaults(session)
    return {"initialized": count}


@router.get("/features")
async def get_feature_flags(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    flags = await feature_flags.get_all_flags(session)
    return {"flags": flags}


@router.put("/features/{flag_name}")
async def toggle_feature_flag(
    flag_name: str,
    body: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    enabled = body.get("enabled")
    if enabled is None:
        raise HTTPException(status_code=400, detail="'enabled' field required")
    try:
        result = await feature_flags.set_flag(session, flag_name, enabled)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    await audit_service.write_audit_log(
        session,
        action="toggle_feature_flag",
        resource_type="feature_flag",
        resource_id=flag_name,
        user_id=current_user.id,
        details={"enabled": enabled},
    )
    return result


@router.post("/features/initialize")
async def initialize_feature_flags(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    count = await feature_flags.initialize_flags(session)
    return {"initialized": count}


@router.get("", response_model=SystemSettingListResponse)
async def list_settings(
    category: str | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    items, total = await settings_service.get_all_settings(session, category, page, per_page)
    return SystemSettingListResponse(
        items=[
            SystemSettingResponse(**settings_service.setting_to_dict(s, hide_secrets=True))
            for s in items
        ],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("", response_model=SystemSettingResponse, status_code=201)
async def create_setting(
    body: SystemSettingCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    setting = await settings_service.upsert_setting(
        session,
        key=body.key,
        value=body.value,
        category=body.category,
        description=body.description,
        is_secret=body.is_secret,
    )
    await audit_service.write_audit_log(
        session,
        action="upsert_setting",
        resource_type="system_setting",
        resource_id=setting.key,
        user_id=current_user.id,
        details={"category": setting.category},
    )
    return SystemSettingResponse(**settings_service.setting_to_dict(setting, hide_secrets=True))


@router.get("/{setting_id}", response_model=SystemSettingResponse)
async def get_setting(
    setting_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    setting = await settings_service.get_setting_by_id(session, setting_id)
    if setting is None:
        raise HTTPException(status_code=404, detail="Setting not found")
    return SystemSettingResponse(**settings_service.setting_to_dict(setting, hide_secrets=True))


@router.put("/{setting_id}", response_model=SystemSettingResponse)
async def update_setting(
    setting_id: uuid.UUID,
    body: SystemSettingUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    setting = await settings_service.get_setting_by_id(session, setting_id)
    if setting is None:
        raise HTTPException(status_code=404, detail="Setting not found")

    setting = await settings_service.update_setting_record(
        session,
        setting,
        value=body.value,
        category=body.category,
        description=body.description,
        is_secret=body.is_secret,
    )
    await audit_service.write_audit_log(
        session,
        action="update_setting",
        resource_type="system_setting",
        resource_id=setting.key,
        user_id=current_user.id,
    )
    return SystemSettingResponse(**settings_service.setting_to_dict(setting, hide_secrets=True))


@router.delete("/{setting_id}", status_code=204)
async def delete_setting(
    setting_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    setting = await settings_service.get_setting_by_id(session, setting_id)
    if setting is None:
        raise HTTPException(status_code=404, detail="Setting not found")
    await audit_service.write_audit_log(
        session,
        action="delete_setting",
        resource_type="system_setting",
        resource_id=setting.key,
        user_id=current_user.id,
    )
    await settings_service.delete_setting_by_id(session, setting_id)

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db
from app.models.media_asset import MediaAsset
from app.models.user import User
from app.schemas.media import (
    AssetTemplateCreate,
    AssetTemplateListResponse,
    AssetTemplateResponse,
    MediaAssetListResponse,
    MediaAssetLogResponse,
    MediaAssetQueueRequest,
    MediaAssetRenderResponse,
    MediaAssetResponse,
    MediaAssetUpdate,
)
from app.services.audit_service import write_audit_log
from app.services.feature_flags import get_flag
from app.services.media_pipeline import (
    create_asset_template,
    delete_asset_template,
    list_asset_templates,
    list_media_assets,
    queue_media_asset,
    update_asset_template,
)
from app.tasks.media_tasks import rerender_media_asset_task, render_media_asset_task

router = APIRouter(prefix="/media", tags=["media"])


async def _require_media_enabled(session: AsyncSession) -> None:
    enabled = await get_flag(session, "media_pipeline")
    if not enabled:
        raise HTTPException(
            status_code=400,
            detail="Feature flag 'media_pipeline' is disabled.",
        )


@router.get("/assets", response_model=MediaAssetListResponse)
async def get_media_assets(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_media_assets(
        session,
        page=page,
        per_page=per_page,
        status=status_filter,
    )
    return MediaAssetListResponse(
        items=[MediaAssetResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("/assets/queue", response_model=MediaAssetResponse, status_code=201)
async def queue_asset(
    body: MediaAssetQueueRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_media_enabled(session)
    try:
        asset = await queue_media_asset(
            session,
            content_package_id=body.content_package_id,
            content_variant_id=body.content_variant_id,
            template_id=body.template_id,
            asset_type=body.asset_type.value,
            format=body.format,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    await write_audit_log(
        session=session,
        action="media_asset_queue",
        resource_type="media_asset",
        resource_id=str(asset.id),
        user_id=current_user.id,
        details={
            "content_package_id": str(body.content_package_id) if body.content_package_id else None,
            "content_variant_id": str(body.content_variant_id) if body.content_variant_id else None,
        },
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return MediaAssetResponse.model_validate(asset)


@router.get("/assets/{asset_id}", response_model=MediaAssetResponse)
async def get_media_asset(
    asset_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    asset = (await session.execute(select(MediaAsset).where(MediaAsset.id == asset_id))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail="Media asset not found")
    return MediaAssetResponse.model_validate(asset)


@router.put("/assets/{asset_id}", response_model=MediaAssetResponse)
async def update_media_asset(
    asset_id: uuid.UUID,
    body: MediaAssetUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    asset = (await session.execute(select(MediaAsset).where(MediaAsset.id == asset_id))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail="Media asset not found")

    payload = body.model_dump(exclude_unset=True)
    for key, value in payload.items():
        setattr(asset, key, value)
    await session.commit()
    await session.refresh(asset)
    await write_audit_log(
        session=session,
        action="media_asset_update",
        resource_type="media_asset",
        resource_id=str(asset.id),
        user_id=current_user.id,
        details={"updated_fields": list(payload.keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return MediaAssetResponse.model_validate(asset)


@router.post("/assets/{asset_id}/render", response_model=MediaAssetRenderResponse)
async def render_asset(
    asset_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_media_enabled(session)
    asset = (await session.execute(select(MediaAsset).where(MediaAsset.id == asset_id))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail="Media asset not found")
    task = render_media_asset_task.delay(str(asset_id))
    await write_audit_log(
        session=session,
        action="media_asset_render_requested",
        resource_type="media_asset",
        resource_id=str(asset.id),
        user_id=current_user.id,
        details={"task_id": task.id},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return MediaAssetRenderResponse(
        asset_id=str(asset.id),
        status=asset.status,
        qc_status=asset.qc_status,
        file_path=asset.file_path,
        version=asset.version,
    )


@router.post("/assets/{asset_id}/rerender", response_model=MediaAssetRenderResponse)
async def rerender_asset(
    asset_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_media_enabled(session)
    asset = (await session.execute(select(MediaAsset).where(MediaAsset.id == asset_id))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail="Media asset not found")
    task = rerender_media_asset_task.delay(str(asset_id))
    await write_audit_log(
        session=session,
        action="media_asset_rerender_requested",
        resource_type="media_asset",
        resource_id=str(asset.id),
        user_id=current_user.id,
        details={"task_id": task.id},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return MediaAssetRenderResponse(
        asset_id=str(asset.id),
        status=asset.status,
        qc_status=asset.qc_status,
        file_path=asset.file_path,
        version=asset.version,
    )


@router.get("/assets/{asset_id}/logs", response_model=MediaAssetLogResponse)
async def media_asset_logs(
    asset_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    asset = (await session.execute(select(MediaAsset).where(MediaAsset.id == asset_id))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail="Media asset not found")
    return MediaAssetLogResponse(asset_id=str(asset.id), logs=asset.render_logs or [])


@router.get("/templates", response_model=AssetTemplateListResponse)
async def get_templates(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_asset_templates(session, page=page, per_page=per_page)
    return AssetTemplateListResponse(
        items=[AssetTemplateResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("/templates", response_model=AssetTemplateResponse, status_code=201)
async def post_template(
    body: AssetTemplateCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    template = await create_asset_template(session, body.model_dump())
    await write_audit_log(
        session=session,
        action="asset_template_create",
        resource_type="asset_template",
        resource_id=str(template.id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AssetTemplateResponse.model_validate(template)


@router.put("/templates/{template_id}", response_model=AssetTemplateResponse)
async def put_template(
    template_id: uuid.UUID,
    body: AssetTemplateCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    template = await update_asset_template(session, template_id, body.model_dump())
    if template is None:
        raise HTTPException(status_code=404, detail="Asset template not found")
    await write_audit_log(
        session=session,
        action="asset_template_update",
        resource_type="asset_template",
        resource_id=str(template.id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AssetTemplateResponse.model_validate(template)


@router.delete("/templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_template(
    template_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await delete_asset_template(session, template_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Asset template not found")
    await write_audit_log(
        session=session,
        action="asset_template_delete",
        resource_type="asset_template",
        resource_id=str(template_id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )

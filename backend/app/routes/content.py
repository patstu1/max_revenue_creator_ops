import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db
from app.models.content_package import ContentPackage
from app.models.user import User
from app.schemas.content import (
    CloneWinnerRequest,
    ContentGenerationOptionsResponse,
    ContentGenerationRequest,
    ContentGenerationResponse,
    ContentGenerationResult,
    ContentPackageListResponse,
    ContentPackageResponse,
    ContentPackageUpdate,
    ContentVariantResponse,
)
from app.services.audit_service import write_audit_log
from app.services.content_generation import (
    batch_generate_content_packages,
    clone_winner_content_package,
    get_generation_options,
    list_content_packages,
    list_content_variants,
)
from app.services.feature_flags import get_flag

router = APIRouter(prefix="/content", tags=["content"])


@router.get("/options", response_model=ContentGenerationOptionsResponse)
async def content_options(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    payload = await get_generation_options(session)
    return ContentGenerationOptionsResponse.model_validate(payload)


@router.post("/generate", response_model=ContentGenerationResponse)
async def generate_content(
    body: ContentGenerationRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enabled = await get_flag(session, "content_generation")
    if not enabled:
        raise HTTPException(
            status_code=400,
            detail="Feature flag 'content_generation' is disabled.",
        )
    try:
        results = await batch_generate_content_packages(
            session,
            platform_id=body.platform_id,
            niche_id=body.niche_id,
            offer_id=body.offer_id,
            landing_page_id=body.landing_page_id,
            pattern_id=body.pattern_id,
            batch_size=body.batch_size,
            current_user=current_user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Generation failed: {str(exc)}")

    await write_audit_log(
        session=session,
        action="content_generate_batch",
        resource_type="content_package",
        resource_id=None,
        user_id=current_user.id,
        details={
            "batch_size": body.batch_size,
            "platform_id": str(body.platform_id),
            "niche_id": str(body.niche_id),
            "result_count": len(results),
        },
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return ContentGenerationResponse(
        items=[ContentGenerationResult(**item) for item in results]
    )


@router.post("/clone-winner", response_model=ContentPackageResponse)
async def clone_winner(
    body: CloneWinnerRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        clone, _variants = await clone_winner_content_package(
            session,
            source_package_id=body.source_package_id,
            current_user=current_user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    await write_audit_log(
        session=session,
        action="content_clone_winner",
        resource_type="content_package",
        resource_id=str(clone.id),
        user_id=current_user.id,
        details={"source_package_id": str(body.source_package_id)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return ContentPackageResponse.model_validate(clone)


@router.get("/packages", response_model=ContentPackageListResponse)
async def get_packages(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_content_packages(
        session,
        page=page,
        per_page=per_page,
        search=search,
        status=status_filter,
    )
    return ContentPackageListResponse(
        items=[ContentPackageResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/packages/{package_id}", response_model=ContentPackageResponse)
async def get_package(
    package_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = (
        await session.execute(select(ContentPackage).where(ContentPackage.id == package_id))
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Content package not found")
    return ContentPackageResponse.model_validate(item)


@router.put("/packages/{package_id}", response_model=ContentPackageResponse)
async def update_package(
    package_id: uuid.UUID,
    body: ContentPackageUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = (
        await session.execute(select(ContentPackage).where(ContentPackage.id == package_id))
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Content package not found")
    payload = body.model_dump(exclude_unset=True)
    for key, value in payload.items():
        setattr(item, key, value)
    await session.commit()
    await session.refresh(item)

    await write_audit_log(
        session=session,
        action="content_package_update",
        resource_type="content_package",
        resource_id=str(item.id),
        user_id=current_user.id,
        details={"updated_fields": list(payload.keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return ContentPackageResponse.model_validate(item)


@router.get("/packages/{package_id}/variants", response_model=list[ContentVariantResponse])
async def get_package_variants(
    package_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = await list_content_variants(session, package_id)
    return [ContentVariantResponse.model_validate(v) for v in rows]


@router.delete("/packages/{package_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_package(
    package_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = (
        await session.execute(select(ContentPackage).where(ContentPackage.id == package_id))
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Content package not found")
    await session.delete(item)
    await session.commit()
    await write_audit_log(
        session=session,
        action="content_package_delete",
        resource_type="content_package",
        resource_id=str(package_id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )

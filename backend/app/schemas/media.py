import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import AssetTemplateType, MediaAssetStatus, MediaAssetType, QCStatus


class MediaAssetBase(BaseModel):
    content_package_id: uuid.UUID | None = None
    content_variant_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    asset_type: MediaAssetType
    format: str | None = None
    file_path: str | None = None


class MediaAssetCreate(MediaAssetBase):
    pass


class MediaAssetUpdate(BaseModel):
    status: MediaAssetStatus | None = None
    qc_status: QCStatus | None = None
    qc_notes: str | None = None
    file_path: str | None = None
    file_size_bytes: int | None = None
    duration_seconds: float | None = None
    resolution: str | None = None


class MediaAssetResponse(BaseModel):
    id: uuid.UUID
    content_package_id: uuid.UUID | None
    content_variant_id: uuid.UUID | None
    template_id: uuid.UUID | None
    asset_type: str
    format: str | None
    file_path: str | None
    file_size_bytes: int | None
    duration_seconds: float | None
    resolution: str | None
    status: str
    qc_status: str
    qc_notes: str | None
    render_logs: list
    version: int
    extra_data: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MediaAssetListResponse(BaseModel):
    items: list[MediaAssetResponse]
    total: int
    page: int
    per_page: int


class AssetTemplateBase(BaseModel):
    name: str = Field(..., max_length=200)
    description: str | None = None
    template_type: AssetTemplateType
    platform_id: uuid.UUID | None = None
    config: dict = Field(default_factory=dict)
    preview_url: str | None = None
    is_active: bool = True


class AssetTemplateCreate(AssetTemplateBase):
    pass


class AssetTemplateResponse(AssetTemplateBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AssetTemplateListResponse(BaseModel):
    items: list[AssetTemplateResponse]
    total: int
    page: int
    per_page: int


class MediaAssetQueueRequest(BaseModel):
    content_package_id: uuid.UUID | None = None
    content_variant_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    asset_type: MediaAssetType = MediaAssetType.VIDEO
    format: str = "mp4"


class MediaAssetRenderResponse(BaseModel):
    asset_id: str
    status: str
    qc_status: str
    file_path: str | None = None
    version: int


class MediaAssetLogResponse(BaseModel):
    asset_id: str
    logs: list

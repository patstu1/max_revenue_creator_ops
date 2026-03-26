import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import TrendSourceType


class TrendSourceBase(BaseModel):
    name: str = Field(..., max_length=200)
    platform_id: uuid.UUID | None = None
    source_type: TrendSourceType
    url: str | None = None
    config: dict = Field(default_factory=dict)
    is_active: bool = True


class TrendSourceCreate(TrendSourceBase):
    pass


class TrendSourceUpdate(BaseModel):
    name: str | None = None
    platform_id: uuid.UUID | None = None
    source_type: TrendSourceType | None = None
    url: str | None = None
    config: dict | None = None
    is_active: bool | None = None


class TrendSourceResponse(TrendSourceBase):
    id: uuid.UUID
    last_ingested_at: datetime | None
    created_at: datetime
    updated_at: datetime
    item_count: int = 0

    model_config = {"from_attributes": True}


class TrendSourceListResponse(BaseModel):
    items: list[TrendSourceResponse]
    total: int
    page: int
    per_page: int


class TrendItemBase(BaseModel):
    source_id: uuid.UUID
    platform_id: uuid.UUID | None = None
    niche_id: uuid.UUID | None = None
    title: str = Field(..., max_length=500)
    description: str | None = None
    url: str | None = None
    external_id: str | None = None
    trending_score: float = 0
    freshness_score: float = 0
    extra_data: dict = Field(default_factory=dict)
    tags: list = Field(default_factory=list)


class TrendItemCreate(TrendItemBase):
    dedupe_hash: str | None = None


class TrendItemResponse(TrendItemBase):
    id: uuid.UUID
    is_processed: bool
    dedupe_hash: str | None
    discovered_at: datetime
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TrendItemListResponse(BaseModel):
    items: list[TrendItemResponse]
    total: int
    page: int
    per_page: int

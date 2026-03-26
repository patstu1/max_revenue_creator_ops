import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import SplitTestEntityType, SplitTestStatus


class SplitTestVariantCreate(BaseModel):
    label: str = Field(..., max_length=200)
    variant_data: dict = Field(default_factory=dict)
    is_control: bool = False


class SplitTestVariantResponse(BaseModel):
    id: uuid.UUID
    split_test_id: uuid.UUID
    label: str
    variant_data: dict
    status: str
    impressions: int
    clicks: int
    conversions: int
    revenue: float
    ctr: float
    cvr: float
    epc: float
    is_control: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SplitTestCreate(BaseModel):
    name: str = Field(..., max_length=300)
    entity_type: SplitTestEntityType
    niche_id: uuid.UUID | None = None
    platform_id: uuid.UUID | None = None
    content_package_id: uuid.UUID | None = None
    min_sample_size: int = 100
    confidence_threshold: float = 0.95
    winning_metric: str = "click_count"
    variants: list[SplitTestVariantCreate] = Field(..., min_length=2)
    config: dict = Field(default_factory=dict)


class SplitTestResponse(BaseModel):
    id: uuid.UUID
    name: str
    entity_type: str
    status: str
    niche_id: uuid.UUID | None
    platform_id: uuid.UUID | None
    content_package_id: uuid.UUID | None
    min_sample_size: int
    confidence_threshold: float
    winning_metric: str
    winner_variant_id: uuid.UUID | None
    started_at: datetime | None
    completed_at: datetime | None
    config: dict
    created_by_id: uuid.UUID | None
    variants: list[SplitTestVariantResponse]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SplitTestListResponse(BaseModel):
    items: list[SplitTestResponse]
    total: int
    page: int
    per_page: int


class SplitTestVariantMetricsUpdate(BaseModel):
    impressions: int | None = None
    clicks: int | None = None
    conversions: int | None = None
    revenue: float | None = None

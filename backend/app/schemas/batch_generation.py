import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class BatchGenerationJobCreate(BaseModel):
    name: str = Field(..., max_length=300)
    niche_id: uuid.UUID | None = None
    platform_id: uuid.UUID | None = None
    offer_id: uuid.UUID | None = None
    target_count: int = Field(50, ge=1, le=500)
    auto_approve: bool = False
    auto_qc: bool = True
    risk_threshold: float = Field(0.3, ge=0, le=1.0)
    prompt_config: dict = Field(default_factory=dict)


class BatchGenerationJobResponse(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    niche_id: uuid.UUID | None
    platform_id: uuid.UUID | None
    offer_id: uuid.UUID | None
    target_count: int
    completed_count: int
    failed_count: int
    auto_approve: bool
    auto_qc: bool
    risk_threshold: float
    prompt_config: dict
    results: dict
    started_at: datetime | None
    completed_at: datetime | None
    created_by_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BatchGenerationJobListResponse(BaseModel):
    items: list[BatchGenerationJobResponse]
    total: int
    page: int
    per_page: int


class LandingPageOfferCreate(BaseModel):
    landing_page_id: uuid.UUID
    offer_ids: list[uuid.UUID] = Field(..., min_length=1)


class LandingPageOfferResponse(BaseModel):
    id: uuid.UUID
    landing_page_id: uuid.UUID
    offer_id: uuid.UUID
    position: int
    headline: str | None
    description: str | None
    cta_text: str | None
    cta_url: str | None
    is_active: bool
    impressions: int
    clicks: int
    conversions: int
    revenue: float
    assigned_at: datetime

    model_config = {"from_attributes": True}


class BatchSummary(BaseModel):
    total_jobs: int
    total_packages_generated: int
    running_jobs: int


class MultiOfferSummary(BaseModel):
    pages_with_multi_offer: int
    total_offer_assignments: int
    total_clicks: int
    total_revenue: float

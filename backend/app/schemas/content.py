import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ContentStatus, ContentVariantType


class ContentPackageBase(BaseModel):
    title: str = Field(..., max_length=500)
    hook: str
    script: str
    short_caption: str | None = None
    long_caption: str | None = None
    hashtags: list = Field(default_factory=list)
    cta_text: str | None = None
    affiliate_angle: str | None = None
    landing_page_recommendation: str | None = None
    visual_brief: str | None = None
    talking_head_variant: str | None = None
    faceless_variant: str | None = None
    broll_variant: str | None = None
    subtitle_text: str | None = None
    metadata_tags: list = Field(default_factory=list)
    disclosure_text: str | None = None
    platform_id: uuid.UUID
    niche_id: uuid.UUID
    pattern_id: uuid.UUID | None = None
    offer_id: uuid.UUID | None = None
    status: ContentStatus = ContentStatus.DRAFT


class ContentPackageCreate(ContentPackageBase):
    generation_model: str | None = None
    generation_prompt_id: str | None = None


class ContentPackageUpdate(BaseModel):
    title: str | None = None
    hook: str | None = None
    script: str | None = None
    short_caption: str | None = None
    long_caption: str | None = None
    hashtags: list | None = None
    cta_text: str | None = None
    status: ContentStatus | None = None
    offer_id: uuid.UUID | None = None


class ContentPackageResponse(ContentPackageBase):
    id: uuid.UUID
    similarity_score: float | None
    risk_score: float | None
    generation_model: str | None
    generation_prompt_id: str | None
    created_by_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ContentPackageListResponse(BaseModel):
    items: list[ContentPackageResponse]
    total: int
    page: int
    per_page: int


class ContentVariantBase(BaseModel):
    package_id: uuid.UUID
    platform_id: uuid.UUID
    variant_type: ContentVariantType
    title: str | None = None
    hook: str | None = None
    caption: str | None = None
    hashtags: list = Field(default_factory=list)
    cta_text: str | None = None
    extra_data: dict = Field(default_factory=dict)
    status: ContentStatus = ContentStatus.DRAFT


class ContentVariantCreate(ContentVariantBase):
    pass


class ContentVariantResponse(ContentVariantBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ContentVariantListResponse(BaseModel):
    items: list[ContentVariantResponse]
    total: int
    page: int
    per_page: int


class ContentGenerationRequest(BaseModel):
    platform_id: uuid.UUID
    niche_id: uuid.UUID
    offer_id: uuid.UUID | None = None
    landing_page_id: uuid.UUID | None = None
    pattern_id: uuid.UUID | None = None
    batch_size: int = Field(default=1, ge=1, le=10)


class ContentGenerationResult(BaseModel):
    package_id: str
    title: str
    status: str
    variant_count: int
    risk_score: float
    similarity_score: float


class ContentGenerationResponse(BaseModel):
    items: list[ContentGenerationResult]


class CloneWinnerRequest(BaseModel):
    source_package_id: uuid.UUID


class ContentOptionItem(BaseModel):
    id: str
    name: str | None = None
    slug: str | None = None
    title: str | None = None
    hook_type: str | None = None
    topic_category: str | None = None
    monetization_suitability_score: float | None = None


class ContentGenerationOptionsResponse(BaseModel):
    platforms: list[ContentOptionItem]
    niches: list[ContentOptionItem]
    offers: list[ContentOptionItem]
    landing_pages: list[ContentOptionItem]
    patterns: list[ContentOptionItem]

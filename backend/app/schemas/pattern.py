import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ExtractedPatternBase(BaseModel):
    trend_item_id: uuid.UUID | None = None
    source_content_url: str | None = None
    hook_type: str | None = None
    opening_structure: str | None = None
    emotional_trigger: str | None = None
    topic_category: str | None = None
    narrative_format: str | None = None
    cta_style: str | None = None
    visual_style: str | None = None
    pace_profile: str | None = None
    caption_style: str | None = None
    asset_type: str | None = None
    estimated_length_seconds: int | None = None
    buyer_intent_score: float | None = None
    platform_fit_score: float | None = None
    monetization_suitability_score: float | None = None
    platform_id: uuid.UUID | None = None
    niche_id: uuid.UUID | None = None
    cluster_id: uuid.UUID | None = None
    raw_data: dict | None = None


class ExtractedPatternCreate(ExtractedPatternBase):
    pass


class ExtractedPatternResponse(ExtractedPatternBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ExtractedPatternListResponse(BaseModel):
    items: list[ExtractedPatternResponse]
    total: int
    page: int
    per_page: int


class PatternClusterBase(BaseModel):
    name: str = Field(..., max_length=200)
    description: str | None = None
    niche_id: uuid.UUID | None = None
    platform_id: uuid.UUID | None = None
    is_active: bool = True


class PatternClusterCreate(PatternClusterBase):
    pass


class PatternClusterResponse(PatternClusterBase):
    id: uuid.UUID
    pattern_count: int
    avg_score: float
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PatternClusterListResponse(BaseModel):
    items: list[PatternClusterResponse]
    total: int
    page: int
    per_page: int


class PatternLeaderboardEntry(BaseModel):
    key: str
    count: int
    avg_monetization_score: float
    avg_buyer_intent_score: float
    avg_platform_fit_score: float


class PatternLeaderboardResponse(BaseModel):
    dimension: str
    items: list[PatternLeaderboardEntry]


class PatternDailyWinnerItem(BaseModel):
    pattern_id: str
    trend_item_id: str | None = None
    hook_type: str | None = None
    topic_category: str | None = None
    narrative_format: str | None = None
    cta_style: str | None = None
    asset_type: str | None = None
    buyer_intent_score: float | None = None
    platform_fit_score: float | None = None
    monetization_suitability_score: float | None = None
    created_at: str


class PatternDailyWinnerReportResponse(BaseModel):
    generated_at: str | None = None
    window_hours: int
    winner_count: int
    winners: list[PatternDailyWinnerItem]

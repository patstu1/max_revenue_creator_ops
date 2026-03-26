import uuid
from datetime import datetime

from pydantic import BaseModel


class PostingTimeAnalysisResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    platform_id: uuid.UUID
    day_of_week: int
    hour_utc: int
    sample_size: int
    avg_views: float
    avg_engagement_rate: float
    avg_clicks: float
    avg_revenue: float
    composite_score: float
    analyzed_at: datetime

    model_config = {"from_attributes": True}


class OptimalPostingWindowResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    platform_id: uuid.UUID
    day_of_week: int
    optimal_hour_utc: int
    fallback_hour_utc: int
    confidence: float
    expected_views: float
    expected_engagement: float
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AccountPostingScheduleResponse(BaseModel):
    account_id: uuid.UUID
    account_username: str
    platform_id: uuid.UUID
    platform_name: str
    windows: list[OptimalPostingWindowResponse]
    heatmap: list[PostingTimeAnalysisResponse]


class PostingScheduleSummary(BaseModel):
    accounts_analyzed: int
    total_windows: int
    last_analysis_at: datetime | None

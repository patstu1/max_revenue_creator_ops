import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.enums import PostStatus


class PostBase(BaseModel):
    publish_job_id: uuid.UUID | None = None
    account_id: uuid.UUID
    platform_id: uuid.UUID
    content_package_id: uuid.UUID | None = None
    external_post_id: str | None = None
    post_url: str | None = None
    post_type: str | None = None
    caption: str | None = None
    posted_at: datetime
    status: PostStatus = PostStatus.PUBLISHED


class PostCreate(PostBase):
    extra_data: dict | None = None


class PostUpdate(BaseModel):
    external_post_id: str | None = None
    post_url: str | None = None
    status: PostStatus | None = None
    caption: str | None = None


class PostResponse(BaseModel):
    id: uuid.UUID
    publish_job_id: uuid.UUID | None
    account_id: uuid.UUID
    platform_id: uuid.UUID
    content_package_id: uuid.UUID | None
    external_post_id: str | None
    post_url: str | None
    post_type: str | None
    caption: str | None
    posted_at: datetime
    status: str
    extra_data: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PostListResponse(BaseModel):
    items: list[PostResponse]
    total: int
    page: int
    per_page: int


class PostMetricBase(BaseModel):
    post_id: uuid.UUID
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    saves: int = 0
    impressions: int = 0
    reach: int = 0
    engagement_rate: float = 0
    watch_time_seconds: float = 0
    click_count: int = 0
    collected_at: datetime


class PostMetricCreate(PostMetricBase):
    pass


class PostMetricResponse(PostMetricBase):
    id: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}


class PostMetricListResponse(BaseModel):
    items: list[PostMetricResponse]
    total: int
    page: int
    per_page: int


class AnalyticsDateRange(BaseModel):
    start_date: datetime
    end_date: datetime


class AnalyticsSummaryCards(BaseModel):
    posts_today: int
    posts_mtd: int
    revenue_today: float
    revenue_mtd: float


class AnalyticsBreakdownRow(BaseModel):
    id: str | None
    name: str
    value: float
    secondary: float | None = None


class AnalyticsTimeseriesPoint(BaseModel):
    date: str
    posts: int
    revenue: float


class AnalyticsResponse(BaseModel):
    range: AnalyticsDateRange
    comparison_range: AnalyticsDateRange | None = None
    summary: AnalyticsSummaryCards
    summary_comparison: AnalyticsSummaryCards | None = None
    top_platforms: list[AnalyticsBreakdownRow]
    top_niches: list[AnalyticsBreakdownRow]
    top_accounts: list[AnalyticsBreakdownRow]
    hook_performance: list[AnalyticsBreakdownRow]
    cta_performance: list[AnalyticsBreakdownRow]
    template_performance: list[AnalyticsBreakdownRow]
    revenue_by_offer: list[AnalyticsBreakdownRow]
    revenue_by_account: list[AnalyticsBreakdownRow]
    revenue_by_platform: list[AnalyticsBreakdownRow]
    timeseries: list[AnalyticsTimeseriesPoint]

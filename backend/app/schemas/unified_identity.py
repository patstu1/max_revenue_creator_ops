"""Pydantic schemas for unified identity, events, LTV, and segments."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field


class IdentityRef(BaseModel):
    identity_type: str = Field(..., description="email | phone | cookie | device_fingerprint | subscriber_id | external_id")
    identity_value: str


class MergeIdentitiesRequest(BaseModel):
    winner_unified_user_id: uuid.UUID
    loser_unified_user_id: uuid.UUID
    reason: str | None = None


class LifecycleUpdate(BaseModel):
    lifecycle_stage: str


class IngestEventRequest(BaseModel):
    identities: list[IdentityRef] = Field(default_factory=list)
    unified_user_id: uuid.UUID | None = None
    event_type: str
    occurred_at: datetime | None = None
    session_id: str | None = None
    channel: str | None = Field(None, description="web | sms | email | api")
    payload: dict[str, Any] = Field(default_factory=dict)


class RecordUserRevenueRequest(BaseModel):
    unified_user_id: uuid.UUID
    amount: Decimal
    currency: str = "USD"
    revenue_kind: Literal["purchase", "refund", "subscription", "cancellation"] = "purchase"
    offer_id: uuid.UUID | None = None
    niche_id: uuid.UUID | None = None
    offer_type: str | None = None
    revenue_event_id: uuid.UUID | None = None
    extra_data: dict[str, Any] | None = None


class UnifiedUserProfileResponse(BaseModel):
    id: uuid.UUID
    primary_email: str | None
    primary_phone: str | None
    acquisition_source: str | None
    acquisition_path: str | None
    trend_source_id: uuid.UUID | None
    content_post_id: uuid.UUID | None
    funnel_id: uuid.UUID | None
    niche_id: uuid.UUID | None
    page_views: int
    sessions_count: int
    engagement_score: Decimal
    lead_score: Decimal
    lifecycle_stage: str
    subscription_status: str | None
    first_seen_at: datetime
    last_activity_at: datetime | None
    first_conversion_at: datetime | None
    subscriber_id: uuid.UUID | None
    total_revenue: Decimal
    order_count: int
    avg_order_value: Decimal | None
    extra_data: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserIdentityResponse(BaseModel):
    id: uuid.UUID
    identity_type: str
    identity_value: str
    is_verified: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserEventResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    occurred_at: datetime
    session_id: str | None
    channel: str | None
    payload: dict[str, Any]

    model_config = {"from_attributes": True}


class LTVMetricsResponse(BaseModel):
    unified_user_id: uuid.UUID
    total_revenue: Decimal
    order_count: int
    avg_order_value: Decimal | None
    revenue_by_offer_type: dict[str, Decimal]
    revenue_by_niche: dict[str, Decimal]
    time_to_first_conversion_seconds: float | None
    retention_curve: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Cohort-style buckets: days_since_first, cumulative_revenue",
    )


class SegmentQuery(BaseModel):
    segment_key: str | None = None
    acquisition_source: str | None = None
    niche_id: uuid.UUID | None = None
    funnel_id: uuid.UUID | None = None
    min_revenue: Decimal | None = None


class SegmentMemberResponse(BaseModel):
    unified_user_id: uuid.UUID
    segment_key: str
    score: float | None
    computed_at: datetime
    segment_meta: dict[str, Any] | None

    model_config = {"from_attributes": True}


class SegmentListResponse(BaseModel):
    items: list[SegmentMemberResponse]
    total: int


class AttributionStep(BaseModel):
    step: str
    detail: dict[str, Any]


class AttributionChainResponse(BaseModel):
    unified_user_id: uuid.UUID
    chain: list[AttributionStep]


class TimelineResponse(BaseModel):
    unified_user_id: uuid.UUID
    events: list[UserEventResponse]
    revenue: list[dict[str, Any]]

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import OfferRotationStrategy


class OfferRotationRuleCreate(BaseModel):
    niche_id: uuid.UUID | None = None
    platform_id: uuid.UUID | None = None
    strategy: OfferRotationStrategy = OfferRotationStrategy.HIGHEST_EPC
    min_impressions_before_rotate: int = 50
    fatigue_threshold_pct: float = 20.0
    fatigue_window_days: int = 7
    is_active: bool = True
    config: dict = Field(default_factory=dict)


class OfferRotationRuleUpdate(BaseModel):
    strategy: OfferRotationStrategy | None = None
    min_impressions_before_rotate: int | None = None
    fatigue_threshold_pct: float | None = None
    fatigue_window_days: int | None = None
    is_active: bool | None = None
    config: dict | None = None


class OfferRotationRuleResponse(BaseModel):
    id: uuid.UUID
    niche_id: uuid.UUID | None
    platform_id: uuid.UUID | None
    strategy: str
    min_impressions_before_rotate: int
    fatigue_threshold_pct: float
    fatigue_window_days: int
    is_active: bool
    config: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OfferRotationRuleListResponse(BaseModel):
    items: list[OfferRotationRuleResponse]
    total: int
    page: int
    per_page: int


class OfferPerformanceSnapshotResponse(BaseModel):
    id: uuid.UUID
    rotation_rule_id: uuid.UUID | None
    offer_id: uuid.UUID
    niche_id: uuid.UUID | None
    platform_id: uuid.UUID | None
    impressions: int
    clicks: int
    conversions: int
    revenue: float
    epc: float
    cvr: float
    ctr: float
    prior_epc: float | None
    fatigue_detected: bool
    recommended_action: str | None
    snapshot_at: datetime

    model_config = {"from_attributes": True}


class OfferPerformanceSnapshotListResponse(BaseModel):
    items: list[OfferPerformanceSnapshotResponse]
    total: int
    page: int
    per_page: int


class OfferEPCRanking(BaseModel):
    offer_id: uuid.UUID
    offer_name: str
    niche_name: str | None
    impressions: int
    clicks: int
    conversions: int
    revenue: float
    epc: float
    cvr: float
    ctr: float
    fatigue_detected: bool
    recommended: bool

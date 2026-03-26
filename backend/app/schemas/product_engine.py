"""Pydantic schemas for product engine APIs."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field


class ProductCreate(BaseModel):
    slug: str
    name: str
    description: str | None = None
    product_type: str = Field(
        ...,
        description="digital_guide | course | premium_report | toolkit | subscription_content | bundle",
    )
    niche_id: uuid.UUID | None = None
    source_funnel_id: uuid.UUID | None = None
    suggested_price_cents: int = 0
    currency: str = "USD"
    quality_threshold: float = 0.7


class ProductUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    suggested_price_cents: int | None = None
    status: str | None = None
    extra_data: dict[str, Any] | None = None


class GenerateBody(BaseModel):
    brief: str | None = None


class AssetCreate(BaseModel):
    asset_kind: str
    storage_uri: str
    version_id: uuid.UUID | None = None
    file_name: str | None = None
    byte_size: int | None = None
    meta: dict[str, Any] | None = None


class BundleCreate(BaseModel):
    slug: str
    name: str
    description: str | None = None
    bundle_price_cents: int
    currency: str = "USD"
    discount_pct: float | None = None
    product_ids: list[uuid.UUID] = Field(default_factory=list)


class UpsellAttach(BaseModel):
    funnel_id: uuid.UUID
    target_product_id: uuid.UUID
    source_product_id: uuid.UUID | None = None
    upsell_kind: str = "upsell"
    order_bump: bool = False
    priority: int = 0
    conditions: dict[str, Any] = Field(default_factory=dict)


class MetricIngest(BaseModel):
    period_start: str
    period_end: str
    conversions: int = 0
    revenue_cents: int = 0
    refunds_cents: int = 0
    views: int = 0
    engagement_score: float = 0


class AllocationRun(BaseModel):
    period_month: str = Field(..., description="YYYY-MM")
    total_budget_cents: int


class DetectCreate(BaseModel):
    funnel_id: uuid.UUID | None = None
    product_type: str = "digital_guide"
    name: str
    slug: str
    niche_id: uuid.UUID | None = None

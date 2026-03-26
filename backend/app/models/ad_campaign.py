"""Paid Amplification Engine models.

Covers ad campaigns, ad sets, ad creatives, spend tracking, and performance metrics
across Meta Ads, TikTok Ads, and Google Ads.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class AdPlatformAccount(UUIDMixin, TimestampMixin, Base):
    """Links an external ad platform account (Meta, TikTok, Google) to the system."""
    __tablename__ = "ad_platform_accounts"

    platform: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    platform_account_id: Mapped[str] = mapped_column(String(300), nullable=False)
    account_name: Mapped[str] = mapped_column(String(300), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    timezone_name: Mapped[str] = mapped_column(String(100), nullable=False, default="UTC")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    daily_budget_cap: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    monthly_budget_cap: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    credentials_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class AdCampaign(UUIDMixin, TimestampMixin, Base):
    """A paid ad campaign on an external platform."""
    __tablename__ = "ad_campaigns"

    ad_platform_account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_platform_accounts.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    platform: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    platform_campaign_id: Mapped[str] = mapped_column(String(300), nullable=True)
    campaign_name: Mapped[str] = mapped_column(String(500), nullable=False)
    campaign_objective: Mapped[str] = mapped_column(String(100), nullable=False, default="conversions")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft", index=True)
    daily_budget: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    lifetime_budget: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    niche: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="SET NULL"), nullable=True,
    )
    source_content_variant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_variants.id", ondelete="SET NULL"), nullable=True,
    )
    source_post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True,
    )
    target_roas: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    auto_scale_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    auto_kill_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    kill_threshold_roas: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    scale_threshold_roas: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    scale_increment_pct: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    max_daily_budget: Mapped[float] = mapped_column(Float, nullable=False, default=500.0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    targeting_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class AdSet(UUIDMixin, TimestampMixin, Base):
    """An ad set / ad group within a campaign."""
    __tablename__ = "ad_sets"

    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_campaigns.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    platform_ad_set_id: Mapped[str] = mapped_column(String(300), nullable=True)
    ad_set_name: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft")
    daily_budget: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    bid_strategy: Mapped[str] = mapped_column(String(100), nullable=False, default="lowest_cost")
    bid_amount: Mapped[float] = mapped_column(Float, nullable=True)
    targeting_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    placements_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    audience_type: Mapped[str] = mapped_column(String(100), nullable=True)
    geo_targets: Mapped[dict] = mapped_column(JSON, nullable=False, default=list)
    age_min: Mapped[int] = mapped_column(Integer, nullable=True)
    age_max: Mapped[int] = mapped_column(Integer, nullable=True)
    gender: Mapped[str] = mapped_column(String(20), nullable=True)


class AdCreative(UUIDMixin, TimestampMixin, Base):
    """An ad creative linked to a content variant or avatar render output."""
    __tablename__ = "ad_creatives"

    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_campaigns.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    ad_set_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_sets.id", ondelete="SET NULL"), nullable=True,
    )
    platform_creative_id: Mapped[str] = mapped_column(String(300), nullable=True)
    creative_name: Mapped[str] = mapped_column(String(500), nullable=False)
    creative_type: Mapped[str] = mapped_column(String(50), nullable=False, default="video")
    source_content_variant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_variants.id", ondelete="SET NULL"), nullable=True,
    )
    source_render_output_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("avatar_render_outputs.id", ondelete="SET NULL"), nullable=True,
    )
    headline: Mapped[str] = mapped_column(String(500), nullable=True)
    primary_text: Mapped[str] = mapped_column(Text, nullable=True)
    call_to_action: Mapped[str] = mapped_column(String(100), nullable=True)
    destination_url: Mapped[str] = mapped_column(String(2000), nullable=True)
    media_url: Mapped[str] = mapped_column(String(2000), nullable=True)
    thumbnail_url: Mapped[str] = mapped_column(String(2000), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft")
    is_winner: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class AdSpendRecord(UUIDMixin, TimestampMixin, Base):
    """Daily spend record for budget tracking."""
    __tablename__ = "ad_spend_records"

    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_campaigns.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    ad_set_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_sets.id", ondelete="SET NULL"), nullable=True,
    )
    ad_creative_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_creatives.id", ondelete="SET NULL"), nullable=True,
    )
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    spend: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    impressions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conversions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revenue: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    cpc: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    cpm: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    ctr: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    roas: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    cost_per_conversion: Mapped[float] = mapped_column(Float, nullable=False, default=0)


class AdPerformanceSnapshot(UUIDMixin, TimestampMixin, Base):
    """Aggregated performance snapshot for campaigns."""
    __tablename__ = "ad_performance_snapshots"

    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_campaigns.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    snapshot_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    total_spend: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    total_impressions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_conversions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_revenue: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    roas: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    avg_cpc: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    avg_cpm: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    avg_ctr: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    profit: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    is_profitable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    recommendation: Mapped[str] = mapped_column(String(50), nullable=True)

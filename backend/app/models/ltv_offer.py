"""High-Ticket / LTV Offer System models.

Supports offer tiers (low/mid/high ticket), subscription tracking,
backend offer chains, and lifetime value calculations.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, Text,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class OfferTier(UUIDMixin, TimestampMixin, Base):
    """Classifies offers into revenue tiers for strategic routing."""
    __tablename__ = "offer_tiers"

    tier_name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    tier_level: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    min_payout: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    max_payout: Mapped[float] = mapped_column(Float, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    strategy_notes: Mapped[str] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class HighTicketOffer(UUIDMixin, TimestampMixin, Base):
    """Extended offer record for high-ticket and subscription offers."""
    __tablename__ = "high_ticket_offers"

    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    tier_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offer_tiers.id", ondelete="SET NULL"), nullable=True, index=True,
    )
    payout_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    payout_type: Mapped[str] = mapped_column(String(50), nullable=False, default="cpa")
    is_recurring: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    recurring_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    recurring_interval_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    avg_retention_months: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    estimated_ltv: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    has_backend_offer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    backend_offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="SET NULL"), nullable=True,
    )
    upsell_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    refund_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    approval_rate: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    qualification_rules: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    niche: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    network: Mapped[str] = mapped_column(String(200), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=True)


class BackendOfferChain(UUIDMixin, TimestampMixin, Base):
    """Defines a chain of offers: front-end → upsell → backend."""
    __tablename__ = "backend_offer_chains"

    chain_name: Mapped[str] = mapped_column(String(300), nullable=False)
    niche: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    frontend_offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="SET NULL"), nullable=True,
    )
    upsell_offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="SET NULL"), nullable=True,
    )
    backend_offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="SET NULL"), nullable=True,
    )
    frontend_payout: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    upsell_payout: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    backend_payout: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    upsell_conversion_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    backend_conversion_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    total_chain_value: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class SubscriptionTracker(UUIDMixin, TimestampMixin, Base):
    """Tracks individual subscription events for LTV calculations."""
    __tablename__ = "subscription_trackers"

    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    subscriber_ref: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    source_post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True,
    )
    source_campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_campaigns.id", ondelete="SET NULL"), nullable=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active", index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cancelled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    payments_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_paid: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    monthly_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    ltv_to_date: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    acquisition_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    profit_to_date: Mapped[float] = mapped_column(Float, nullable=False, default=0)


class LTVCohort(UUIDMixin, TimestampMixin, Base):
    """Aggregated LTV cohort for revenue intelligence."""
    __tablename__ = "ltv_cohorts"

    cohort_month: Mapped[str] = mapped_column(String(7), nullable=False, index=True)
    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="SET NULL"), nullable=True, index=True,
    )
    niche: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, default="organic")
    subscribers_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    churned_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_ltv: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    total_revenue: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    avg_acquisition_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    avg_retention_months: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    roi: Mapped[float] = mapped_column(Float, nullable=False, default=0)

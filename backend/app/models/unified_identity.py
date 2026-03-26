"""Unified identity, events, revenue rollups, segments, and merge audit for creator ops."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class UnifiedUser(UUIDMixin, TimestampMixin, Base):
    """Canonical end-user profile (distinct from staff `users` auth table)."""

    __tablename__ = "unified_users"

    primary_email: Mapped[str | None] = mapped_column(String(500), nullable=True, index=True)
    primary_phone: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)

    acquisition_source: Mapped[str | None] = mapped_column(
        String(80), nullable=True, index=True
    )
    acquisition_path: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    trend_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trend_sources.id", ondelete="SET NULL"), nullable=True
    )
    content_post_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True
    )
    funnel_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("funnels.id", ondelete="SET NULL"), nullable=True
    )

    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True
    )

    page_views: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sessions_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    engagement_score: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False, default=0)
    lead_score: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False, default=0)

    lifecycle_stage: Mapped[str] = mapped_column(
        String(80), nullable=False, default="anonymous", index=True
    )
    subscription_status: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)

    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    last_activity_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    first_conversion_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    subscriber_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subscribers.id", ondelete="SET NULL"), nullable=True, index=True
    )

    total_revenue: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    order_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_order_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)

    extra_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    identities = relationship("UserIdentity", back_populates="unified_user", cascade="all, delete-orphan")
    events = relationship("UserEvent", back_populates="unified_user", cascade="all, delete-orphan")
    revenue_rows = relationship("UserRevenue", back_populates="unified_user", cascade="all, delete-orphan")
    segment_rows = relationship("UserSegment", back_populates="unified_user", cascade="all, delete-orphan")
    revenue_events = relationship("RevenueEvent", back_populates="unified_user")


class UserIdentity(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "user_identities"
    __table_args__ = (
        UniqueConstraint("identity_type", "identity_value", name="uq_user_identity_type_value"),
    )

    unified_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("unified_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    identity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    identity_value: Mapped[str] = mapped_column(String(750), nullable=False, index=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    unified_user = relationship("UnifiedUser", back_populates="identities")


class UserEvent(UUIDMixin, Base):
    __tablename__ = "user_events"

    unified_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("unified_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    session_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    channel: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    unified_user = relationship("UnifiedUser", back_populates="events")


class UserRevenue(UUIDMixin, Base):
    __tablename__ = "user_revenue"

    unified_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("unified_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revenue_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("revenue_events.id", ondelete="SET NULL"), nullable=True, index=True
    )
    offer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    offer_type: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    revenue_kind: Mapped[str] = mapped_column(
        String(40), nullable=False, default="purchase", index=True
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    extra_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    unified_user = relationship("UnifiedUser", back_populates="revenue_rows")


class UserSegment(UUIDMixin, Base):
    """Materialized segment membership for a unified user (dynamic rules, refreshed periodically)."""

    __tablename__ = "user_segments"
    __table_args__ = (UniqueConstraint("unified_user_id", "segment_key", name="uq_user_segment_key"),)

    unified_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("unified_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    segment_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    score: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    segment_meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    unified_user = relationship("UnifiedUser", back_populates="segment_rows")


class IdentityMergeLog(UUIDMixin, Base):
    __tablename__ = "identity_merge_log"

    winner_unified_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("unified_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    loser_unified_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    merged_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    merged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    winner = relationship("UnifiedUser", foreign_keys=[winner_unified_user_id])

"""Multi-Account Scaling Engine models.

Account fleet management, winner cloning across accounts/languages/geos.
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class AccountFleet(UUIDMixin, TimestampMixin, Base):
    """A logical group of social accounts operated together."""
    __tablename__ = "account_fleets"

    fleet_name: Mapped[str] = mapped_column(String(300), nullable=False)
    niche: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    geo_region: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    strategy: Mapped[str] = mapped_column(String(100), nullable=False, default="clone_winners")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    total_accounts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class FleetMembership(UUIDMixin, TimestampMixin, Base):
    """Maps a social account to a fleet."""
    __tablename__ = "fleet_memberships"

    fleet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("account_fleets.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="clone_target")
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    posting_cap_per_day: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=120)


class CloneJob(UUIDMixin, TimestampMixin, Base):
    """A job to clone winning content across fleet accounts."""
    __tablename__ = "clone_jobs"

    fleet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("account_fleets.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    source_post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True,
    )
    source_content_variant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_variants.id", ondelete="SET NULL"), nullable=True,
    )
    target_language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    target_geo: Mapped[str] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending", index=True)
    accounts_targeted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accounts_posted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accounts_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    translate_caption: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    adapt_hashtags: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    stagger_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    results_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class CloneJobTarget(UUIDMixin, TimestampMixin, Base):
    """Individual account target within a clone job."""
    __tablename__ = "clone_job_targets"

    clone_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clone_jobs.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False,
    )
    created_post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    adapted_caption: Mapped[str] = mapped_column(Text, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)

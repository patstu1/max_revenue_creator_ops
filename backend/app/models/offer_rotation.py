import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class OfferRotationRule(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "offer_rotation_rules"

    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id"), nullable=True, index=True
    )
    platform_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=True, index=True
    )
    strategy: Mapped[str] = mapped_column(
        String(50), default="highest_epc", nullable=False
    )
    min_impressions_before_rotate: Mapped[int] = mapped_column(
        Integer, default=50, nullable=False
    )
    fatigue_threshold_pct: Mapped[float] = mapped_column(
        Float, default=20.0, nullable=False
    )
    fatigue_window_days: Mapped[int] = mapped_column(
        Integer, default=7, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    niche = relationship("Niche")
    platform = relationship("Platform")
    snapshots = relationship(
        "OfferPerformanceSnapshot",
        back_populates="rotation_rule",
        cascade="all, delete-orphan",
    )


class OfferPerformanceSnapshot(UUIDMixin, Base):
    __tablename__ = "offer_performance_snapshots"

    rotation_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offer_rotation_rules.id"), nullable=True, index=True
    )
    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id"), nullable=False, index=True
    )
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id"), nullable=True, index=True
    )
    platform_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=True, index=True
    )
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conversions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    revenue: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    epc: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    cvr: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    ctr: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    prior_epc: Mapped[float | None] = mapped_column(Float, nullable=True)
    fatigue_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recommended_action: Mapped[str | None] = mapped_column(String(100), nullable=True)
    snapshot_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    rotation_rule = relationship("OfferRotationRule", back_populates="snapshots")
    offer = relationship("Offer")
    niche = relationship("Niche")
    platform = relationship("Platform")

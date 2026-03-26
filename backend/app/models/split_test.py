import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class SplitTest(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "split_tests"

    name: Mapped[str] = mapped_column(String(300), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft", index=True)
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id"), nullable=True, index=True
    )
    platform_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=True, index=True
    )
    content_package_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_packages.id"), nullable=True, index=True
    )
    min_sample_size: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.95, nullable=False)
    winning_metric: Mapped[str] = mapped_column(String(50), default="click_count", nullable=False)
    winner_variant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )

    variants = relationship("SplitTestVariant", back_populates="split_test", cascade="all, delete-orphan")
    niche = relationship("Niche")
    platform = relationship("Platform")
    content_package = relationship("ContentPackage")
    created_by = relationship("User")


class SplitTestVariant(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "split_test_variants"

    split_test_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("split_tests.id"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    variant_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conversions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    revenue: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    ctr: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    cvr: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    epc: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    is_control: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    split_test = relationship("SplitTest", back_populates="variants")

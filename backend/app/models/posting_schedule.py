import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class PostingTimeAnalysis(UUIDMixin, Base):
    __tablename__ = "posting_time_analyses"

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False, index=True
    )
    platform_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    hour_utc: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_views: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_engagement_rate: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_clicks: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_revenue: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    composite_score: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    analyzed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    account = relationship("Account")
    platform = relationship("Platform")


class OptimalPostingWindow(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "optimal_posting_windows"

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False, index=True
    )
    platform_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    optimal_hour_utc: Mapped[int] = mapped_column(Integer, nullable=False)
    fallback_hour_utc: Mapped[int] = mapped_column(Integer, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    expected_views: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    expected_engagement: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    account = relationship("Account")
    platform = relationship("Platform")

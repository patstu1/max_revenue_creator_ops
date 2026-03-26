import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class TrackingPixel(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "tracking_pixels"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    pixel_id: Mapped[str] = mapped_column(String(200), nullable=False)
    access_token: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    inject_on_all_pages: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    niche_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    event_config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    fires_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    landing_page_pixels = relationship("LandingPagePixel", back_populates="pixel", cascade="all, delete-orphan")


class LandingPagePixel(UUIDMixin, Base):
    __tablename__ = "landing_page_pixels"

    landing_page_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("landing_pages.id"), nullable=False, index=True
    )
    pixel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tracking_pixels.id"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    events: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    landing_page = relationship("LandingPage")
    pixel = relationship("TrackingPixel", back_populates="landing_page_pixels")

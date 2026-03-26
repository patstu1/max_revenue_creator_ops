import uuid

from sqlalchemy import Float, ForeignKey, Integer, JSON, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class ExtractedPattern(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "extracted_patterns"

    trend_item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trend_items.id"), nullable=True, index=True
    )
    source_content_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    hook_type: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    opening_structure: Mapped[str | None] = mapped_column(String(100), nullable=True)
    emotional_trigger: Mapped[str | None] = mapped_column(String(100), nullable=True)
    topic_category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    narrative_format: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cta_style: Mapped[str | None] = mapped_column(String(100), nullable=True)
    visual_style: Mapped[str | None] = mapped_column(String(100), nullable=True)
    pace_profile: Mapped[str | None] = mapped_column(String(100), nullable=True)
    caption_style: Mapped[str | None] = mapped_column(String(100), nullable=True)
    asset_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    estimated_length_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    buyer_intent_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    platform_fit_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    monetization_suitability_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    platform_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=True, index=True
    )
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id"), nullable=True, index=True
    )
    cluster_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pattern_clusters.id"), nullable=True, index=True
    )
    raw_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    trend_item = relationship("TrendItem", back_populates="extracted_patterns")
    platform = relationship("Platform", back_populates="extracted_patterns")
    niche = relationship("Niche", back_populates="extracted_patterns")
    cluster = relationship("PatternCluster", back_populates="patterns")
    content_packages = relationship("ContentPackage", back_populates="pattern")

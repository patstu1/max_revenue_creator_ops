import uuid

from sqlalchemy import Float, ForeignKey, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class ContentPackage(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "content_packages"

    title: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    hook: Mapped[str] = mapped_column(Text, nullable=False)
    script: Mapped[str] = mapped_column(Text, nullable=False)
    short_caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    long_caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    hashtags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    cta_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    affiliate_angle: Mapped[str | None] = mapped_column(Text, nullable=True)
    landing_page_recommendation: Mapped[str | None] = mapped_column(Text, nullable=True)
    visual_brief: Mapped[str | None] = mapped_column(Text, nullable=True)
    talking_head_variant: Mapped[str | None] = mapped_column(Text, nullable=True)
    faceless_variant: Mapped[str | None] = mapped_column(Text, nullable=True)
    broll_variant: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtitle_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    disclosure_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    platform_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=False, index=True
    )
    niche_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id"), nullable=False, index=True
    )
    pattern_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("extracted_patterns.id"), nullable=True
    )
    offer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft", index=True)
    similarity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    generation_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    generation_prompt_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )

    platform = relationship("Platform", back_populates="content_packages")
    niche = relationship("Niche", back_populates="content_packages")
    pattern = relationship("ExtractedPattern", back_populates="content_packages")
    offer = relationship("Offer", back_populates="content_packages")
    created_by = relationship("User")
    variants = relationship("ContentVariant", back_populates="package")
    media_assets = relationship("MediaAsset", back_populates="content_package")
    publish_jobs = relationship("PublishJob", back_populates="content_package")
    posts = relationship("Post", back_populates="content_package")

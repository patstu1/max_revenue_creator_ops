import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Niche(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "niches"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    parent = relationship("Niche", remote_side="Niche.id", back_populates="children")
    children = relationship("Niche", back_populates="parent")
    accounts = relationship("Account", back_populates="niche")
    trend_items = relationship("TrendItem", back_populates="niche")
    extracted_patterns = relationship("ExtractedPattern", back_populates="niche")
    pattern_clusters = relationship("PatternCluster", back_populates="niche")
    content_packages = relationship("ContentPackage", back_populates="niche")
    offers = relationship("Offer", back_populates="niche")

from sqlalchemy import Boolean, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Platform(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "platforms"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    icon_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    accounts = relationship("Account", back_populates="platform")
    trend_sources = relationship("TrendSource", back_populates="platform")
    trend_items = relationship("TrendItem", back_populates="platform")
    extracted_patterns = relationship("ExtractedPattern", back_populates="platform")
    pattern_clusters = relationship("PatternCluster", back_populates="platform")
    content_packages = relationship("ContentPackage", back_populates="platform")
    content_variants = relationship("ContentVariant", back_populates="platform")
    asset_templates = relationship("AssetTemplate", back_populates="platform")
    publish_queues = relationship("PublishQueue", back_populates="platform")
    posts = relationship("Post", back_populates="platform")

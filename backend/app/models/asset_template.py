import uuid

from sqlalchemy import Boolean, ForeignKey, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class AssetTemplate(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "asset_templates"

    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    template_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    platform_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=True, index=True
    )
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    preview_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    platform = relationship("Platform", back_populates="asset_templates")
    media_assets = relationship("MediaAsset", back_populates="template")

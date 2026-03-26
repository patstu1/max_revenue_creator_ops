import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class HookMutation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "hook_mutations"

    source_content_package_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_packages.id"), nullable=False, index=True
    )
    source_hook: Mapped[str] = mapped_column(Text, nullable=False)
    mutated_hook: Mapped[str] = mapped_column(Text, nullable=False)
    mutation_strategy: Mapped[str] = mapped_column(String(100), nullable=False)
    similarity_score: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False, index=True)
    generation_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id"), nullable=True, index=True
    )
    platform_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=True, index=True
    )
    deployed_package_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_packages.id"), nullable=True
    )
    performance_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )

    source_package = relationship(
        "ContentPackage", foreign_keys=[source_content_package_id]
    )
    deployed_package = relationship(
        "ContentPackage", foreign_keys=[deployed_package_id]
    )
    niche = relationship("Niche")
    platform = relationship("Platform")
    created_by = relationship("User")

import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class HookTemplate(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "hook_templates"

    niche: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    hook_text: Mapped[str] = mapped_column(Text, nullable=False)
    emotion_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    intent_level: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    performance = relationship("HookPerformance", back_populates="hook_template", uselist=False)


class HookPerformance(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "hook_performance"

    hook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("hook_templates.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    avg_views: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_retention: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    ctr: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    conversions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    revenue: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    hook_template = relationship("HookTemplate", back_populates="performance")

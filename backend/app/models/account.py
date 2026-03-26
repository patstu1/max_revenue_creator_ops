import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Account(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("platform_id", "username", name="uq_accounts_platform_username"),
    )

    platform_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=False, index=True
    )
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id"), nullable=True, index=True
    )
    username: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    stage: Mapped[str] = mapped_column(String(50), nullable=False, default="planned", index=True)
    operating_mode: Mapped[str] = mapped_column(String(50), nullable=False, default="normal")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    follower_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    following_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    post_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    health_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_externally_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    platform = relationship("Platform", back_populates="accounts")
    niche = relationship("Niche", back_populates="accounts")
    stage_history = relationship("AccountStageHistory", back_populates="account", order_by="AccountStageHistory.created_at")
    health_events = relationship("AccountHealthEvent", back_populates="account", order_by="AccountHealthEvent.created_at")
    publish_queues = relationship("PublishQueue", back_populates="account")
    publish_jobs = relationship("PublishJob", back_populates="account")
    posts = relationship("Post", back_populates="account")
    affiliate_links = relationship("AffiliateLink", back_populates="account")
    revenue_events = relationship("RevenueEvent", back_populates="account")
    revenue_loop_content = relationship(
        "ContentItem",
        back_populates="account",
        foreign_keys="ContentItem.account_id",
    )

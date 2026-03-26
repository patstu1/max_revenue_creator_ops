import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Post(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "posts"

    publish_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("publish_jobs.id"), nullable=True
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False, index=True
    )
    platform_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=False, index=True
    )
    content_package_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_packages.id"), nullable=True, index=True
    )
    external_post_id: Mapped[str | None] = mapped_column(String(500), nullable=True, index=True)
    post_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    post_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    posted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="published", index=True)
    extra_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    publish_job = relationship("PublishJob", back_populates="posts")
    account = relationship("Account", back_populates="posts")
    platform = relationship("Platform", back_populates="posts")
    content_package = relationship("ContentPackage", back_populates="posts")
    metrics = relationship("PostMetric", back_populates="post", order_by="PostMetric.collected_at")
    affiliate_links = relationship("AffiliateLink", back_populates="post")
    click_events = relationship("ClickEvent", back_populates="post")
    revenue_events = relationship("RevenueEvent", back_populates="post")

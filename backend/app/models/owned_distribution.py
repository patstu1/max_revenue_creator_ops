"""Owned Distribution Engine: newsletter, web push, and on-site content hub."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class EmailTemplate(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "email_templates"

    name: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    body_html: Mapped[str] = mapped_column(Text, nullable=False)
    body_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    variables: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True
    )

    niche = relationship("Niche")
    campaigns = relationship("EmailCampaign", back_populates="template")


class EmailCampaign(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "email_campaigns"

    name: Mapped[str] = mapped_column(String(400), nullable=False, index=True)
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("email_templates.id", ondelete="SET NULL"), nullable=True
    )
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    preview_text: Mapped[str | None] = mapped_column(String(300), nullable=True)
    body_html: Mapped[str] = mapped_column(Text, nullable=False)
    body_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    segment_filter: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft", index=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sender_from_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sender_from_email: Mapped[str | None] = mapped_column(String(300), nullable=True)
    resend_parent_campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("email_campaigns.id", ondelete="SET NULL"), nullable=True
    )
    resend_target_non_openers: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    automation_trigger: Mapped[str | None] = mapped_column(String(80), nullable=True)
    stats_cache: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    template = relationship("EmailTemplate", back_populates="campaigns")
    events = relationship("EmailEvent", back_populates="campaign", cascade="all, delete-orphan")


class EmailEvent(UUIDMixin, Base):
    __tablename__ = "email_events"

    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("email_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subscriber_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subscribers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    external_message_id: Mapped[str | None] = mapped_column(String(300), nullable=True, index=True)
    tracking_token: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    click_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    campaign = relationship("EmailCampaign", back_populates="events")
    subscriber = relationship("Subscriber")


class PushSubscriber(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "push_subscribers"

    endpoint: Mapped[str] = mapped_column(Text, nullable=False)
    p256dh: Mapped[str] = mapped_column(String(500), nullable=False)
    auth: Mapped[str] = mapped_column(String(300), nullable=False)
    subscriber_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subscribers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    user_agent: Mapped[str | None] = mapped_column(String(500), nullable=True)
    opt_in_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    opted_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

    subscriber = relationship("Subscriber")
    niche = relationship("Niche")


class PushCampaign(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "push_campaigns"

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    icon_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    action_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    segment_filter: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft", index=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    stats_cache: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    events = relationship("PushEvent", back_populates="campaign", cascade="all, delete-orphan")


class PushEvent(UUIDMixin, Base):
    __tablename__ = "push_events"

    push_campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("push_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    push_subscriber_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("push_subscribers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    campaign = relationship("PushCampaign", back_populates="events")
    push_subscriber = relationship("PushSubscriber")


class ContentCategory(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "content_categories"

    slug: Mapped[str] = mapped_column(String(200), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    seo_title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    niche = relationship("Niche")
    pages = relationship("ContentPage", back_populates="category")


class ContentPage(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "content_pages"

    slug: Mapped[str] = mapped_column(String(220), nullable=False, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    body_html: Mapped[str] = mapped_column(Text, nullable=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    post_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft", index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    meta_title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    meta_description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    canonical_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    related_page_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    revalidate_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=3600)
    is_indexable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    category = relationship("ContentCategory", back_populates="pages")
    niche = relationship("Niche")
    post = relationship("Post")

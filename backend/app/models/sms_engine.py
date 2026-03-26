"""SMS Engine models.

Twilio-backed SMS/MMS sequences for owned audience monetization.
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class SMSSubscriber(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "sms_subscribers"

    phone_e164: Mapped[str] = mapped_column(String(20), nullable=False, unique=True, index=True)
    country_code: Mapped[str] = mapped_column(String(5), nullable=False, default="US")
    niche: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    source_post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True,
    )
    source_campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ad_campaigns.id", ondelete="SET NULL"), nullable=True,
    )
    opt_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    opted_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    opted_out_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    tags: Mapped[dict] = mapped_column(JSON, nullable=False, default=list)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class SMSSequence(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "sms_sequences"

    name: Mapped[str] = mapped_column(String(300), nullable=False)
    niche: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    trigger_type: Mapped[str] = mapped_column(String(50), nullable=False, default="opt_in")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    total_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class SMSSequenceStep(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "sms_sequence_steps"

    sequence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sms_sequences.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    delay_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    message_body: Mapped[str] = mapped_column(Text, nullable=False)
    media_url: Mapped[str] = mapped_column(String(2000), nullable=True)
    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id", ondelete="SET NULL"), nullable=True,
    )
    link_url: Mapped[str] = mapped_column(String(2000), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class SMSSendLog(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "sms_send_logs"

    subscriber_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sms_subscribers.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    sequence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sms_sequences.id", ondelete="SET NULL"), nullable=True,
    )
    step_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sms_sequence_steps.id", ondelete="SET NULL"), nullable=True,
    )
    provider_message_id: Mapped[str] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="queued", index=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    clicked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    converted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    revenue: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)

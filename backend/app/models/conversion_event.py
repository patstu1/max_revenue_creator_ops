import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, JSON, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDMixin


class ConversionEvent(UUIDMixin, Base):
    __tablename__ = "conversion_events"

    click_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("click_events.id"), nullable=True, index=True
    )
    affiliate_link_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("affiliate_links.id"), nullable=False, index=True
    )
    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id"), nullable=False, index=True
    )
    conversion_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    external_conversion_id: Mapped[str | None] = mapped_column(String(500), nullable=True)
    payout_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    extra_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    converted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    click_event = relationship("ClickEvent", back_populates="conversion_events")
    affiliate_link = relationship("AffiliateLink", back_populates="conversion_events")
    offer = relationship("Offer", back_populates="conversion_events")
    revenue_events = relationship("RevenueEvent", back_populates="conversion_event")

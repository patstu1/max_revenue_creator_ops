import uuid
from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, JSON, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Offer(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "offers"

    name: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    offer_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id"), nullable=True, index=True
    )
    payout_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    payout_type: Mapped[str] = mapped_column(String(50), nullable=False)
    url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    niche = relationship("Niche", back_populates="offers")
    landing_pages = relationship("LandingPage", back_populates="offer")
    affiliate_links = relationship("AffiliateLink", back_populates="offer")
    content_packages = relationship("ContentPackage", back_populates="offer")
    conversion_events = relationship("ConversionEvent", back_populates="offer")
    revenue_events = relationship("RevenueEvent", back_populates="offer")

"""Owned products, versions, bundles, upsells, metrics, and capital allocation."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Product(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "products"

    slug: Mapped[str] = mapped_column(String(220), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    product_type: Mapped[str] = mapped_column(
        String(80), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="draft", index=True
    )
    niche_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_funnel_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("funnels.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_signal: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    suggested_price_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    stripe_product_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    stripe_default_price_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    quality_score: Mapped[float] = mapped_column(Numeric(5, 4), nullable=False, default=0)
    quality_threshold: Mapped[float] = mapped_column(Numeric(5, 4), nullable=False, default=0.7)
    pricing_tiers: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    upsell_config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    extra_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    niche = relationship("Niche")
    source_funnel = relationship("Funnel")
    versions = relationship("ProductVersion", back_populates="product", cascade="all, delete-orphan")
    assets = relationship("ProductAsset", back_populates="product", cascade="all, delete-orphan")
    metrics = relationship("ProductMetric", back_populates="product", cascade="all, delete-orphan")


class ProductVersion(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "product_versions"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    structure: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    body_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    body_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ai_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft", index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    product = relationship("Product", back_populates="versions")
    assets = relationship("ProductAsset", back_populates="version")


class ProductAsset(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "product_assets"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    asset_kind: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    storage_uri: Mapped[str] = mapped_column(String(2000), nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(500), nullable=True)
    byte_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    product = relationship("Product", back_populates="assets")
    version = relationship("ProductVersion", back_populates="assets")


class Bundle(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "bundles"

    slug: Mapped[str] = mapped_column(String(220), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    bundle_price_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    discount_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 3), nullable=True)
    stripe_price_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    analytics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    items = relationship("BundleProduct", back_populates="bundle", cascade="all, delete-orphan")


class BundleProduct(UUIDMixin, Base):
    __tablename__ = "bundle_products"

    bundle_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("bundles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    bundle = relationship("Bundle", back_populates="items")
    product = relationship("Product")


class Upsell(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "upsells"

    funnel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("funnels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    upsell_kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conditions: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    order_bump: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    stripe_price_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    funnel = relationship("Funnel")
    source_product = relationship("Product", foreign_keys=[source_product_id])
    target_product = relationship("Product", foreign_keys=[target_product_id])


class ProductMetric(UUIDMixin, Base):
    __tablename__ = "product_metrics"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    period_end: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    conversions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revenue_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    refunds_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    views: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    engagement_score: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False, default=0)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    product = relationship("Product", back_populates="metrics")


class CapitalAllocation(UUIDMixin, TimestampMixin, Base):
    """Budget scaling recommendations per product (capital allocation engine)."""

    __tablename__ = "capital_allocations"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period_month: Mapped[str] = mapped_column(String(7), nullable=False, index=True)
    recommended_spend_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    actual_spend_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expected_roi: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    rationale: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="proposed", index=True)

    product = relationship("Product")

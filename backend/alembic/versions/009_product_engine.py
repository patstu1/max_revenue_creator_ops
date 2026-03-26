"""Product engine: products, versions, bundles, upsells, metrics, capital allocation.

Revision ID: 009_product_engine
Revises: 008_owned_distribution
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON


revision = "009_product_engine"
down_revision = "008_owned_distribution"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("slug", sa.String(220), nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("product_type", sa.String(80), nullable=False),
        sa.Column("status", sa.String(40), nullable=False, server_default="draft"),
        sa.Column("niche_id", UUID(as_uuid=True), nullable=True),
        sa.Column("source_funnel_id", UUID(as_uuid=True), nullable=True),
        sa.Column("source_signal", JSON, nullable=False, server_default="{}"),
        sa.Column("suggested_price_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        sa.Column("stripe_product_id", sa.String(120), nullable=True),
        sa.Column("stripe_default_price_id", sa.String(120), nullable=True),
        sa.Column("quality_score", sa.Numeric(5, 4), nullable=False, server_default="0"),
        sa.Column("quality_threshold", sa.Numeric(5, 4), nullable=False, server_default="0.7"),
        sa.Column("pricing_tiers", JSON, nullable=False, server_default="{}"),
        sa.Column("upsell_config", JSON, nullable=False, server_default="{}"),
        sa.Column("extra_data", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["niche_id"], ["niches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_funnel_id"], ["funnels.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_products_slug", "products", ["slug"])
    op.create_index("ix_products_name", "products", ["name"])
    op.create_index("ix_products_product_type", "products", ["product_type"])
    op.create_index("ix_products_status", "products", ["status"])
    op.create_index("ix_products_niche_id", "products", ["niche_id"])
    op.create_index("ix_products_source_funnel_id", "products", ["source_funnel_id"])
    op.create_index("ix_products_stripe_product_id", "products", ["stripe_product_id"])

    op.create_table(
        "product_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("structure", JSON, nullable=False, server_default="{}"),
        sa.Column("body_html", sa.Text(), nullable=True),
        sa.Column("body_markdown", sa.Text(), nullable=True),
        sa.Column("ai_model", sa.String(120), nullable=True),
        sa.Column("ai_metadata", JSON, nullable=True),
        sa.Column("status", sa.String(40), nullable=False, server_default="draft"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_product_versions_product_id", "product_versions", ["product_id"])
    op.create_index("ix_product_versions_status", "product_versions", ["status"])

    op.create_table(
        "product_assets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), nullable=False),
        sa.Column("version_id", UUID(as_uuid=True), nullable=True),
        sa.Column("asset_kind", sa.String(80), nullable=False),
        sa.Column("storage_uri", sa.String(2000), nullable=False),
        sa.Column("file_name", sa.String(500), nullable=True),
        sa.Column("byte_size", sa.Integer(), nullable=True),
        sa.Column("meta", JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["product_versions.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_product_assets_product_id", "product_assets", ["product_id"])
    op.create_index("ix_product_assets_version_id", "product_assets", ["version_id"])
    op.create_index("ix_product_assets_asset_kind", "product_assets", ["asset_kind"])

    op.create_table(
        "bundles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("slug", sa.String(220), nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("bundle_price_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        sa.Column("discount_pct", sa.Numeric(6, 3), nullable=True),
        sa.Column("stripe_price_id", sa.String(120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("analytics", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_bundles_slug", "bundles", ["slug"])

    op.create_table(
        "bundle_products",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("bundle_id", UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["bundle_id"], ["bundles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("bundle_id", "product_id", name="uq_bundle_product"),
    )
    op.create_index("ix_bundle_products_bundle_id", "bundle_products", ["bundle_id"])
    op.create_index("ix_bundle_products_product_id", "bundle_products", ["product_id"])

    op.create_table(
        "upsells",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("funnel_id", UUID(as_uuid=True), nullable=False),
        sa.Column("source_product_id", UUID(as_uuid=True), nullable=True),
        sa.Column("target_product_id", UUID(as_uuid=True), nullable=False),
        sa.Column("upsell_kind", sa.String(40), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("conditions", JSON, nullable=False, server_default="{}"),
        sa.Column("order_bump", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("stripe_price_id", sa.String(120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["funnel_id"], ["funnels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_product_id"], ["products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_product_id"], ["products.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_upsells_funnel_id", "upsells", ["funnel_id"])
    op.create_index("ix_upsells_source_product_id", "upsells", ["source_product_id"])
    op.create_index("ix_upsells_target_product_id", "upsells", ["target_product_id"])
    op.create_index("ix_upsells_upsell_kind", "upsells", ["upsell_kind"])

    op.create_table(
        "product_metrics",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("conversions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("revenue_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("refunds_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("views", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("engagement_score", sa.Numeric(10, 4), nullable=False, server_default="0"),
        sa.Column("meta", JSON, nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_product_metrics_product_id", "product_metrics", ["product_id"])
    op.create_index("ix_product_metrics_period_start", "product_metrics", ["period_start"])
    op.create_index("ix_product_metrics_recorded_at", "product_metrics", ["recorded_at"])

    op.create_table(
        "capital_allocations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), nullable=False),
        sa.Column("period_month", sa.String(7), nullable=False),
        sa.Column("recommended_spend_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("actual_spend_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("expected_roi", sa.Numeric(12, 4), nullable=True),
        sa.Column("rationale", JSON, nullable=False, server_default="{}"),
        sa.Column("status", sa.String(40), nullable=False, server_default="proposed"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_capital_allocations_product_id", "capital_allocations", ["product_id"])
    op.create_index("ix_capital_allocations_period_month", "capital_allocations", ["period_month"])
    op.create_index("ix_capital_allocations_status", "capital_allocations", ["status"])


def downgrade() -> None:
    op.drop_table("capital_allocations")
    op.drop_table("product_metrics")
    op.drop_table("upsells")
    op.drop_table("bundle_products")
    op.drop_table("bundles")
    op.drop_table("product_assets")
    op.drop_table("product_versions")
    op.drop_table("products")

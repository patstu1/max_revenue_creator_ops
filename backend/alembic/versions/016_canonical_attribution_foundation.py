"""Canonical attribution foundation tables and lineage columns.

Revision ID: 016_canonical_attribution
Revises: 015_content_items_account_machine_meta
Create Date: 2026-03-26 12:30:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "016_canonical_attribution"
down_revision = "015_content_items_account_machine_meta"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "external_event_receipts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_system", sa.String(length=64), nullable=False),
        sa.Column("source_event_id", sa.String(length=255), nullable=False),
        sa.Column("idempotency_key", sa.String(length=500), nullable=False),
        sa.Column("signature_valid", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("payload_hash", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default=sa.text("'accepted'")),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_external_receipt_idempotency"),
        sa.UniqueConstraint("source_system", "source_event_id", name="uq_external_receipt_source_event"),
    )
    op.create_index("ix_external_receipts_received_at", "external_event_receipts", ["received_at"], unique=False)

    op.create_table(
        "checkout_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False, server_default=sa.text("'stripe'")),
        sa.Column("provider_session_id", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default=sa.text("'created'")),
        sa.Column("content_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("variant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("publish_job_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("channel_account_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("offer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("landing_page_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("funnel_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("redirect_event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_identity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("amount_cents", sa.Integer(), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["channel_account_id"], ["accounts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["content_id"], ["content_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_identity_id"], ["unified_users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["funnel_id"], ["funnels.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["landing_page_id"], ["landing_pages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["post_id"], ["rl_content_posts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["publish_job_id"], ["publish_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["variant_id"], ["content_variants.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider", "provider_session_id", name="uq_checkout_provider_session"),
    )
    op.create_index("ix_checkout_sessions_created_at", "checkout_sessions", ["created_at"], unique=False)
    op.create_index("ix_checkout_sessions_provider_session_id", "checkout_sessions", ["provider_session_id"], unique=False)

    op.create_table(
        "canonical_attribution_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("source_system", sa.String(length=64), nullable=False),
        sa.Column("source_event_id", sa.String(length=255), nullable=True),
        sa.Column("idempotency_key", sa.String(length=500), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("content_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("variant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("publish_job_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("channel_account_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("offer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("landing_page_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("funnel_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("redirect_event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("checkout_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("conversion_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revenue_event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_identity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.ForeignKeyConstraint(["channel_account_id"], ["accounts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["checkout_session_id"], ["checkout_sessions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["content_id"], ["content_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["conversion_id"], ["rl_conversions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_identity_id"], ["unified_users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["funnel_id"], ["funnels.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["landing_page_id"], ["landing_pages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["post_id"], ["rl_content_posts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["publish_job_id"], ["publish_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["redirect_event_id"], ["canonical_attribution_events.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["revenue_event_id"], ["rl_revenue_events.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["variant_id"], ["content_variants.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_canonical_attr_events_idempotency"),
    )
    op.create_index("ix_canonical_attr_events_event_type", "canonical_attribution_events", ["event_type"], unique=False)
    op.create_index("ix_canonical_attr_events_source_system", "canonical_attribution_events", ["source_system"], unique=False)
    op.create_index("ix_canonical_attr_events_occurred_at", "canonical_attribution_events", ["occurred_at"], unique=False)
    op.create_index("ix_canonical_attr_events_content_id", "canonical_attribution_events", ["content_id"], unique=False)
    op.create_index("ix_canonical_attr_events_checkout_session_id", "canonical_attribution_events", ["checkout_session_id"], unique=False)
    op.create_index("ix_canonical_attr_events_source_event", "canonical_attribution_events", ["source_system", "source_event_id"], unique=False)

    for table in ("rl_clicks", "rl_conversions", "rl_revenue_events"):
        op.add_column(table, sa.Column("variant_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.add_column(table, sa.Column("publish_job_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.add_column(table, sa.Column("channel_account_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.add_column(table, sa.Column("landing_page_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.add_column(table, sa.Column("funnel_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.add_column(table, sa.Column("redirect_event_id", postgresql.UUID(as_uuid=True), nullable=True))

    op.add_column("rl_clicks", sa.Column("offer_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("rl_conversions", sa.Column("checkout_session_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("rl_revenue_events", sa.Column("checkout_session_id", postgresql.UUID(as_uuid=True), nullable=True))

    op.create_index("ix_rl_clicks_variant_id", "rl_clicks", ["variant_id"], unique=False)
    op.create_index("ix_rl_clicks_publish_job_id", "rl_clicks", ["publish_job_id"], unique=False)
    op.create_index("ix_rl_clicks_channel_account_id", "rl_clicks", ["channel_account_id"], unique=False)
    op.create_index("ix_rl_clicks_landing_page_id", "rl_clicks", ["landing_page_id"], unique=False)
    op.create_index("ix_rl_clicks_funnel_id", "rl_clicks", ["funnel_id"], unique=False)
    op.create_index("ix_rl_clicks_redirect_event_id", "rl_clicks", ["redirect_event_id"], unique=False)
    op.create_index("ix_rl_clicks_offer_id", "rl_clicks", ["offer_id"], unique=False)
    op.create_foreign_key("fk_rl_clicks_variant_id", "rl_clicks", "content_variants", ["variant_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_clicks_publish_job_id", "rl_clicks", "publish_jobs", ["publish_job_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_clicks_channel_account_id", "rl_clicks", "accounts", ["channel_account_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_clicks_landing_page_id", "rl_clicks", "landing_pages", ["landing_page_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_clicks_funnel_id", "rl_clicks", "funnels", ["funnel_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_clicks_redirect_event_id", "rl_clicks", "canonical_attribution_events", ["redirect_event_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_clicks_offer_id", "rl_clicks", "offers", ["offer_id"], ["id"], ondelete="SET NULL")

    op.create_index("ix_rl_conversions_variant_id", "rl_conversions", ["variant_id"], unique=False)
    op.create_index("ix_rl_conversions_publish_job_id", "rl_conversions", ["publish_job_id"], unique=False)
    op.create_index("ix_rl_conversions_channel_account_id", "rl_conversions", ["channel_account_id"], unique=False)
    op.create_index("ix_rl_conversions_landing_page_id", "rl_conversions", ["landing_page_id"], unique=False)
    op.create_index("ix_rl_conversions_funnel_id", "rl_conversions", ["funnel_id"], unique=False)
    op.create_index("ix_rl_conversions_redirect_event_id", "rl_conversions", ["redirect_event_id"], unique=False)
    op.create_index("ix_rl_conversions_checkout_session_id", "rl_conversions", ["checkout_session_id"], unique=False)
    op.create_foreign_key("fk_rl_conversions_variant_id", "rl_conversions", "content_variants", ["variant_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_conversions_publish_job_id", "rl_conversions", "publish_jobs", ["publish_job_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_conversions_channel_account_id", "rl_conversions", "accounts", ["channel_account_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_conversions_landing_page_id", "rl_conversions", "landing_pages", ["landing_page_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_conversions_funnel_id", "rl_conversions", "funnels", ["funnel_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_conversions_redirect_event_id", "rl_conversions", "canonical_attribution_events", ["redirect_event_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_conversions_checkout_session_id", "rl_conversions", "checkout_sessions", ["checkout_session_id"], ["id"], ondelete="SET NULL")

    op.create_index("ix_rl_revenue_events_variant_id", "rl_revenue_events", ["variant_id"], unique=False)
    op.create_index("ix_rl_revenue_events_publish_job_id", "rl_revenue_events", ["publish_job_id"], unique=False)
    op.create_index("ix_rl_revenue_events_channel_account_id", "rl_revenue_events", ["channel_account_id"], unique=False)
    op.create_index("ix_rl_revenue_events_landing_page_id", "rl_revenue_events", ["landing_page_id"], unique=False)
    op.create_index("ix_rl_revenue_events_funnel_id", "rl_revenue_events", ["funnel_id"], unique=False)
    op.create_index("ix_rl_revenue_events_redirect_event_id", "rl_revenue_events", ["redirect_event_id"], unique=False)
    op.create_index("ix_rl_revenue_events_checkout_session_id", "rl_revenue_events", ["checkout_session_id"], unique=False)
    op.create_foreign_key("fk_rl_revenue_events_variant_id", "rl_revenue_events", "content_variants", ["variant_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_revenue_events_publish_job_id", "rl_revenue_events", "publish_jobs", ["publish_job_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_revenue_events_channel_account_id", "rl_revenue_events", "accounts", ["channel_account_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_revenue_events_landing_page_id", "rl_revenue_events", "landing_pages", ["landing_page_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_revenue_events_funnel_id", "rl_revenue_events", "funnels", ["funnel_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_revenue_events_redirect_event_id", "rl_revenue_events", "canonical_attribution_events", ["redirect_event_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_rl_revenue_events_checkout_session_id", "rl_revenue_events", "checkout_sessions", ["checkout_session_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint("fk_rl_revenue_events_checkout_session_id", "rl_revenue_events", type_="foreignkey")
    op.drop_constraint("fk_rl_revenue_events_redirect_event_id", "rl_revenue_events", type_="foreignkey")
    op.drop_constraint("fk_rl_revenue_events_funnel_id", "rl_revenue_events", type_="foreignkey")
    op.drop_constraint("fk_rl_revenue_events_landing_page_id", "rl_revenue_events", type_="foreignkey")
    op.drop_constraint("fk_rl_revenue_events_channel_account_id", "rl_revenue_events", type_="foreignkey")
    op.drop_constraint("fk_rl_revenue_events_publish_job_id", "rl_revenue_events", type_="foreignkey")
    op.drop_constraint("fk_rl_revenue_events_variant_id", "rl_revenue_events", type_="foreignkey")
    op.drop_index("ix_rl_revenue_events_checkout_session_id", table_name="rl_revenue_events")
    op.drop_index("ix_rl_revenue_events_redirect_event_id", table_name="rl_revenue_events")
    op.drop_index("ix_rl_revenue_events_funnel_id", table_name="rl_revenue_events")
    op.drop_index("ix_rl_revenue_events_landing_page_id", table_name="rl_revenue_events")
    op.drop_index("ix_rl_revenue_events_channel_account_id", table_name="rl_revenue_events")
    op.drop_index("ix_rl_revenue_events_publish_job_id", table_name="rl_revenue_events")
    op.drop_index("ix_rl_revenue_events_variant_id", table_name="rl_revenue_events")

    op.drop_constraint("fk_rl_conversions_checkout_session_id", "rl_conversions", type_="foreignkey")
    op.drop_constraint("fk_rl_conversions_redirect_event_id", "rl_conversions", type_="foreignkey")
    op.drop_constraint("fk_rl_conversions_funnel_id", "rl_conversions", type_="foreignkey")
    op.drop_constraint("fk_rl_conversions_landing_page_id", "rl_conversions", type_="foreignkey")
    op.drop_constraint("fk_rl_conversions_channel_account_id", "rl_conversions", type_="foreignkey")
    op.drop_constraint("fk_rl_conversions_publish_job_id", "rl_conversions", type_="foreignkey")
    op.drop_constraint("fk_rl_conversions_variant_id", "rl_conversions", type_="foreignkey")
    op.drop_index("ix_rl_conversions_checkout_session_id", table_name="rl_conversions")
    op.drop_index("ix_rl_conversions_redirect_event_id", table_name="rl_conversions")
    op.drop_index("ix_rl_conversions_funnel_id", table_name="rl_conversions")
    op.drop_index("ix_rl_conversions_landing_page_id", table_name="rl_conversions")
    op.drop_index("ix_rl_conversions_channel_account_id", table_name="rl_conversions")
    op.drop_index("ix_rl_conversions_publish_job_id", table_name="rl_conversions")
    op.drop_index("ix_rl_conversions_variant_id", table_name="rl_conversions")

    op.drop_constraint("fk_rl_clicks_offer_id", "rl_clicks", type_="foreignkey")
    op.drop_constraint("fk_rl_clicks_redirect_event_id", "rl_clicks", type_="foreignkey")
    op.drop_constraint("fk_rl_clicks_funnel_id", "rl_clicks", type_="foreignkey")
    op.drop_constraint("fk_rl_clicks_landing_page_id", "rl_clicks", type_="foreignkey")
    op.drop_constraint("fk_rl_clicks_channel_account_id", "rl_clicks", type_="foreignkey")
    op.drop_constraint("fk_rl_clicks_publish_job_id", "rl_clicks", type_="foreignkey")
    op.drop_constraint("fk_rl_clicks_variant_id", "rl_clicks", type_="foreignkey")
    op.drop_index("ix_rl_clicks_offer_id", table_name="rl_clicks")
    op.drop_index("ix_rl_clicks_redirect_event_id", table_name="rl_clicks")
    op.drop_index("ix_rl_clicks_funnel_id", table_name="rl_clicks")
    op.drop_index("ix_rl_clicks_landing_page_id", table_name="rl_clicks")
    op.drop_index("ix_rl_clicks_channel_account_id", table_name="rl_clicks")
    op.drop_index("ix_rl_clicks_publish_job_id", table_name="rl_clicks")
    op.drop_index("ix_rl_clicks_variant_id", table_name="rl_clicks")

    op.drop_column("rl_revenue_events", "checkout_session_id")
    op.drop_column("rl_revenue_events", "redirect_event_id")
    op.drop_column("rl_revenue_events", "funnel_id")
    op.drop_column("rl_revenue_events", "landing_page_id")
    op.drop_column("rl_revenue_events", "channel_account_id")
    op.drop_column("rl_revenue_events", "publish_job_id")
    op.drop_column("rl_revenue_events", "variant_id")

    op.drop_column("rl_conversions", "checkout_session_id")
    op.drop_column("rl_conversions", "redirect_event_id")
    op.drop_column("rl_conversions", "funnel_id")
    op.drop_column("rl_conversions", "landing_page_id")
    op.drop_column("rl_conversions", "channel_account_id")
    op.drop_column("rl_conversions", "publish_job_id")
    op.drop_column("rl_conversions", "variant_id")

    op.drop_column("rl_clicks", "offer_id")
    op.drop_column("rl_clicks", "redirect_event_id")
    op.drop_column("rl_clicks", "funnel_id")
    op.drop_column("rl_clicks", "landing_page_id")
    op.drop_column("rl_clicks", "channel_account_id")
    op.drop_column("rl_clicks", "publish_job_id")
    op.drop_column("rl_clicks", "variant_id")

    op.drop_index("ix_canonical_attr_events_source_event", table_name="canonical_attribution_events")
    op.drop_index("ix_canonical_attr_events_checkout_session_id", table_name="canonical_attribution_events")
    op.drop_index("ix_canonical_attr_events_content_id", table_name="canonical_attribution_events")
    op.drop_index("ix_canonical_attr_events_occurred_at", table_name="canonical_attribution_events")
    op.drop_index("ix_canonical_attr_events_source_system", table_name="canonical_attribution_events")
    op.drop_index("ix_canonical_attr_events_event_type", table_name="canonical_attribution_events")
    op.drop_table("canonical_attribution_events")

    op.drop_index("ix_checkout_sessions_provider_session_id", table_name="checkout_sessions")
    op.drop_index("ix_checkout_sessions_created_at", table_name="checkout_sessions")
    op.drop_table("checkout_sessions")

    op.drop_index("ix_external_receipts_received_at", table_name="external_event_receipts")
    op.drop_table("external_event_receipts")

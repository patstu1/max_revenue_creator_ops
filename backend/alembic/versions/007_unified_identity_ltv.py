"""Unified identity, LTV rollups, segments, merge log; optional revenue_events.unified_user_id.

Revision ID: 007_unified_identity
Revises: 006_encrypted_settings
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON


revision = "007_unified_identity"
down_revision = "006_encrypted_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "unified_users",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("primary_email", sa.String(500), nullable=True),
        sa.Column("primary_phone", sa.String(50), nullable=True),
        sa.Column("acquisition_source", sa.String(80), nullable=True),
        sa.Column("acquisition_path", sa.String(120), nullable=True),
        sa.Column("trend_source_id", UUID(as_uuid=True), nullable=True),
        sa.Column("content_post_id", UUID(as_uuid=True), nullable=True),
        sa.Column("funnel_id", UUID(as_uuid=True), nullable=True),
        sa.Column("niche_id", UUID(as_uuid=True), nullable=True),
        sa.Column("page_views", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sessions_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("engagement_score", sa.Numeric(10, 4), nullable=False, server_default="0"),
        sa.Column("lead_score", sa.Numeric(10, 4), nullable=False, server_default="0"),
        sa.Column("lifecycle_stage", sa.String(80), nullable=False, server_default="anonymous"),
        sa.Column("subscription_status", sa.String(80), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_conversion_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("subscriber_id", UUID(as_uuid=True), nullable=True),
        sa.Column("total_revenue", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("order_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("avg_order_value", sa.Numeric(14, 2), nullable=True),
        sa.Column("extra_data", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["trend_source_id"], ["trend_sources.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["content_post_id"], ["posts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["funnel_id"], ["funnels.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["niche_id"], ["niches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subscriber_id"], ["subscribers.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_unified_users_primary_email", "unified_users", ["primary_email"])
    op.create_index("ix_unified_users_primary_phone", "unified_users", ["primary_phone"])
    op.create_index("ix_unified_users_acquisition_source", "unified_users", ["acquisition_source"])
    op.create_index("ix_unified_users_niche_id", "unified_users", ["niche_id"])
    op.create_index("ix_unified_users_lifecycle_stage", "unified_users", ["lifecycle_stage"])
    op.create_index("ix_unified_users_subscription_status", "unified_users", ["subscription_status"])
    op.create_index("ix_unified_users_first_seen_at", "unified_users", ["first_seen_at"])
    op.create_index("ix_unified_users_last_activity_at", "unified_users", ["last_activity_at"])
    op.create_index("ix_unified_users_subscriber_id", "unified_users", ["subscriber_id"])

    op.create_table(
        "user_identities",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("unified_user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("identity_type", sa.String(50), nullable=False),
        sa.Column("identity_value", sa.String(750), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["unified_user_id"], ["unified_users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("identity_type", "identity_value", name="uq_user_identity_type_value"),
    )
    op.create_index("ix_user_identities_unified_user_id", "user_identities", ["unified_user_id"])
    op.create_index("ix_user_identities_identity_type", "user_identities", ["identity_type"])
    op.create_index("ix_user_identities_identity_value", "user_identities", ["identity_value"])

    op.create_table(
        "user_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("unified_user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("session_id", sa.String(120), nullable=True),
        sa.Column("channel", sa.String(50), nullable=True),
        sa.Column("payload", JSON, nullable=False, server_default="{}"),
        sa.ForeignKeyConstraint(["unified_user_id"], ["unified_users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_user_events_unified_user_id", "user_events", ["unified_user_id"])
    op.create_index("ix_user_events_event_type", "user_events", ["event_type"])
    op.create_index("ix_user_events_occurred_at", "user_events", ["occurred_at"])
    op.create_index("ix_user_events_session_id", "user_events", ["session_id"])
    op.create_index("ix_user_events_channel", "user_events", ["channel"])
    op.create_index("ix_user_events_user_time", "user_events", ["unified_user_id", "occurred_at"])

    op.create_table(
        "user_revenue",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("unified_user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("revenue_event_id", UUID(as_uuid=True), nullable=True),
        sa.Column("offer_id", UUID(as_uuid=True), nullable=True),
        sa.Column("niche_id", UUID(as_uuid=True), nullable=True),
        sa.Column("offer_type", sa.String(80), nullable=True),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        sa.Column("revenue_kind", sa.String(40), nullable=False, server_default="purchase"),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("extra_data", JSON, nullable=True),
        sa.ForeignKeyConstraint(["unified_user_id"], ["unified_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["revenue_event_id"], ["revenue_events.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["niche_id"], ["niches.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_user_revenue_unified_user_id", "user_revenue", ["unified_user_id"])
    op.create_index("ix_user_revenue_revenue_event_id", "user_revenue", ["revenue_event_id"])
    op.create_index("ix_user_revenue_offer_id", "user_revenue", ["offer_id"])
    op.create_index("ix_user_revenue_niche_id", "user_revenue", ["niche_id"])
    op.create_index("ix_user_revenue_offer_type", "user_revenue", ["offer_type"])
    op.create_index("ix_user_revenue_revenue_kind", "user_revenue", ["revenue_kind"])
    op.create_index("ix_user_revenue_recorded_at", "user_revenue", ["recorded_at"])

    op.create_table(
        "user_segments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("unified_user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("segment_key", sa.String(80), nullable=False),
        sa.Column("score", sa.Numeric(10, 4), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("segment_meta", JSON, nullable=True),
        sa.ForeignKeyConstraint(["unified_user_id"], ["unified_users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("unified_user_id", "segment_key", name="uq_user_segment_key"),
    )
    op.create_index("ix_user_segments_unified_user_id", "user_segments", ["unified_user_id"])
    op.create_index("ix_user_segments_segment_key", "user_segments", ["segment_key"])
    op.create_index("ix_user_segments_computed_at", "user_segments", ["computed_at"])

    op.create_table(
        "identity_merge_log",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("winner_unified_user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("loser_unified_user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.String(500), nullable=True),
        sa.Column("merged_by_user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("merged_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("details", JSON, nullable=True),
        sa.ForeignKeyConstraint(["winner_unified_user_id"], ["unified_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["merged_by_user_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_identity_merge_winner", "identity_merge_log", ["winner_unified_user_id"])
    op.create_index("ix_identity_merge_loser", "identity_merge_log", ["loser_unified_user_id"])
    op.create_index("ix_identity_merge_merged_at", "identity_merge_log", ["merged_at"])

    op.add_column(
        "revenue_events",
        sa.Column("unified_user_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_revenue_events_unified_user_id", "revenue_events", ["unified_user_id"])
    op.create_foreign_key(
        "fk_revenue_events_unified_user_id",
        "revenue_events",
        "unified_users",
        ["unified_user_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_revenue_events_unified_user_id", "revenue_events", type_="foreignkey")
    op.drop_index("ix_revenue_events_unified_user_id", table_name="revenue_events")
    op.drop_column("revenue_events", "unified_user_id")

    op.drop_table("identity_merge_log")
    op.drop_table("user_segments")
    op.drop_table("user_revenue")
    op.drop_table("user_events")
    op.drop_table("user_identities")
    op.drop_table("unified_users")

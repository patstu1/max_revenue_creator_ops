"""Verified revenue loop: rl_content_posts, clicks, conversions, revenue, cost.

Revision ID: 013_verified_revenue_loop
Revises: 012_revenue_loop
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "013_verified_revenue_loop"
down_revision = "012_revenue_loop"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rl_content_posts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["content_id"], ["content_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rl_content_posts_content_id", "rl_content_posts", ["content_id"])

    op.add_column(
        "content_items",
        sa.Column("content_post_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_content_items_content_post_id_rl",
        "content_items",
        "rl_content_posts",
        ["content_post_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "content_items",
        sa.Column("attributed_clicks", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "content_items",
        sa.Column("attributed_conversions", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "content_items",
        sa.Column("revenue_cents", sa.BigInteger(), nullable=False, server_default="0"),
    )
    op.add_column(
        "content_items",
        sa.Column("cost_cents", sa.BigInteger(), nullable=False, server_default="0"),
    )

    op.create_table(
        "rl_clicks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "clicked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("referrer", sa.String(length=2000), nullable=True),
        sa.ForeignKeyConstraint(["content_id"], ["content_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["post_id"], ["rl_content_posts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rl_clicks_content_id", "rl_clicks", ["content_id"])
    op.create_index("ix_rl_clicks_post_id", "rl_clicks", ["post_id"])
    op.create_index("ix_rl_clicks_clicked_at", "rl_clicks", ["clicked_at"])

    op.create_table(
        "rl_conversions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=500), nullable=False),
        sa.Column("content_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("offer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("extra", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["content_id"], ["content_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["post_id"], ["rl_content_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_rl_conversions_idempotency_key"),
    )
    op.create_index("ix_rl_conversions_content_id", "rl_conversions", ["content_id"])
    op.create_index("ix_rl_conversions_post_id", "rl_conversions", ["post_id"])
    op.create_index("ix_rl_conversions_offer_id", "rl_conversions", ["offer_id"])

    op.create_table(
        "rl_revenue_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=500), nullable=False),
        sa.Column("content_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("offer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False, server_default="USD"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["content_id"], ["content_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["post_id"], ["rl_content_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_rl_revenue_events_idempotency_key"),
    )
    op.create_index("ix_rl_revenue_events_content_id", "rl_revenue_events", ["content_id"])
    op.create_index("ix_rl_revenue_events_post_id", "rl_revenue_events", ["post_id"])
    op.create_index("ix_rl_revenue_events_offer_id", "rl_revenue_events", ["offer_id"])

    op.create_table(
        "rl_cost_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=500), nullable=False),
        sa.Column("content_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("cost_type", sa.String(length=32), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False, server_default="USD"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["content_id"], ["content_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["post_id"], ["rl_content_posts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_rl_cost_events_idempotency_key"),
    )
    op.create_index("ix_rl_cost_events_content_id", "rl_cost_events", ["content_id"])
    op.create_index("ix_rl_cost_events_post_id", "rl_cost_events", ["post_id"])


def downgrade() -> None:
    op.drop_index("ix_rl_cost_events_post_id", table_name="rl_cost_events")
    op.drop_index("ix_rl_cost_events_content_id", table_name="rl_cost_events")
    op.drop_table("rl_cost_events")

    op.drop_index("ix_rl_revenue_events_offer_id", table_name="rl_revenue_events")
    op.drop_index("ix_rl_revenue_events_post_id", table_name="rl_revenue_events")
    op.drop_index("ix_rl_revenue_events_content_id", table_name="rl_revenue_events")
    op.drop_table("rl_revenue_events")

    op.drop_index("ix_rl_conversions_offer_id", table_name="rl_conversions")
    op.drop_index("ix_rl_conversions_post_id", table_name="rl_conversions")
    op.drop_index("ix_rl_conversions_content_id", table_name="rl_conversions")
    op.drop_table("rl_conversions")

    op.drop_index("ix_rl_clicks_clicked_at", table_name="rl_clicks")
    op.drop_index("ix_rl_clicks_post_id", table_name="rl_clicks")
    op.drop_index("ix_rl_clicks_content_id", table_name="rl_clicks")
    op.drop_table("rl_clicks")

    op.drop_constraint("fk_content_items_content_post_id_rl", "content_items", type_="foreignkey")
    op.drop_column("content_items", "cost_cents")
    op.drop_column("content_items", "revenue_cents")
    op.drop_column("content_items", "attributed_conversions")
    op.drop_column("content_items", "attributed_clicks")
    op.drop_column("content_items", "content_post_id")

    op.drop_index("ix_rl_content_posts_content_id", table_name="rl_content_posts")
    op.drop_table("rl_content_posts")

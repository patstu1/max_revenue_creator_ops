"""Stripe webhook idempotency table.

Revision ID: 010_stripe_idempotency
Revises: 009_product_engine
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "010_stripe_idempotency"
down_revision = "009_product_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stripe_processed_events",
        sa.Column("stripe_event_id", sa.String(255), primary_key=True, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("stripe_processed_events")

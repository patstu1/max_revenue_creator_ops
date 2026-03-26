"""Add external_txn_id to rl_conversions and rl_revenue_events for Stripe payment_intent.

Revision ID: 014_rl_stripe_external_txn
Revises: 013_verified_revenue_loop
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "014_rl_stripe_external_txn"
down_revision = "013_verified_revenue_loop"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "rl_conversions",
        sa.Column("external_txn_id", sa.String(length=255), nullable=True),
    )
    op.execute(
        """
        CREATE UNIQUE INDEX ix_rl_conversions_external_txn_id
        ON rl_conversions (external_txn_id)
        WHERE external_txn_id IS NOT NULL
        """
    )

    op.add_column(
        "rl_revenue_events",
        sa.Column("external_txn_id", sa.String(length=255), nullable=True),
    )
    op.execute(
        """
        CREATE UNIQUE INDEX ix_rl_revenue_events_external_txn_id
        ON rl_revenue_events (external_txn_id)
        WHERE external_txn_id IS NOT NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_rl_revenue_events_external_txn_id")
    op.drop_column("rl_revenue_events", "external_txn_id")
    op.execute("DROP INDEX IF EXISTS ix_rl_conversions_external_txn_id")
    op.drop_column("rl_conversions", "external_txn_id")

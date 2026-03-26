"""expand alembic_version.version_num length to 64 chars

Revision ID: 014a_expand_alembic_len
Revises: 014_rl_stripe_external_txn
Create Date: 2026-03-26 10:05:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "014a_expand_alembic_len"
down_revision = "014_rl_stripe_external_txn"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # enlarge column so long revision ids can be persisted
    op.alter_column(
        "alembic_version",
        "version_num",
        existing_type=sa.VARCHAR(length=32),
        type_=sa.VARCHAR(length=64),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "alembic_version",
        "version_num",
        existing_type=sa.VARCHAR(length=64),
        type_=sa.VARCHAR(length=32),
        existing_nullable=False,
    )

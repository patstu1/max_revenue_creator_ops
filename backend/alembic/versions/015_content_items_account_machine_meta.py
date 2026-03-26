"""Link revenue-loop content_items to accounts + machine_meta for seasoning/viral."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "015_content_items_account_machine_meta"
down_revision = "014a_expand_alembic_len"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "content_items",
        sa.Column("account_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_content_items_account_id", "content_items", ["account_id"], unique=False)
    op.create_foreign_key(
        "fk_content_items_account_id_accounts",
        "content_items",
        "accounts",
        ["account_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column(
        "content_items",
        sa.Column(
            "machine_meta",
            JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_constraint("fk_content_items_account_id_accounts", "content_items", type_="foreignkey")
    op.drop_index("ix_content_items_account_id", table_name="content_items")
    op.drop_column("content_items", "machine_meta")
    op.drop_column("content_items", "account_id")

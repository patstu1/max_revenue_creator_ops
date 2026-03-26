"""Encrypt secret system_settings at rest.

Revision ID: 006_encrypted_settings
Revises: 005_scaling
Create Date: 2026-03-24
"""

from __future__ import annotations

import base64
import hashlib
import json
import os

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision = "006_encrypted_settings"
down_revision = "005_scaling"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("system_settings", sa.Column("encrypted_value", sa.Text(), nullable=True))

    secret = os.environ.get("SECRET_KEY", "change-me-to-a-random-secret-key")
    try:
        from cryptography.fernet import Fernet
    except ImportError:
        return

    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    f = Fernet(key)

    conn = op.get_bind()
    rows = conn.execute(
        text(
            "SELECT id, value FROM system_settings "
            "WHERE is_secret = true AND encrypted_value IS NULL"
        )
    ).fetchall()

    for row in rows:
        sid, val = row[0], row[1]
        if not isinstance(val, dict):
            continue
        if val.get("_encrypted") is True:
            continue
        try:
            raw = json.dumps(val, separators=(",", ":"), sort_keys=True).encode("utf-8")
            token = f.encrypt(raw).decode("ascii")
            marker = json.dumps({"_encrypted": True})
            conn.execute(
                text(
                    "UPDATE system_settings SET encrypted_value = :enc, "
                    "value = CAST(:marker AS jsonb) WHERE id = :id"
                ),
                {"enc": token, "marker": marker, "id": sid},
            )
        except Exception:
            continue


def downgrade() -> None:
    op.drop_column("system_settings", "encrypted_value")

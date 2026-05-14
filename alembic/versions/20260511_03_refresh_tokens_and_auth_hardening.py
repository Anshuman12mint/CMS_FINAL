"""Refresh tokens and auth hardening

Revision ID: 20260511_03
Revises: 20260511_02
Create Date: 2026-05-11 20:55:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260511_03"
down_revision = "20260511_02"
branch_labels = None
depends_on = None


def _tableNames() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return set(inspector.get_table_names())


def _indexNames(tableName: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {index["name"] for index in inspector.get_indexes(tableName)}


def upgrade() -> None:
    if "refresh_tokens" not in _tableNames():
        op.create_table(
            "refresh_tokens",
            sa.Column("refresh_token_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
            sa.Column("token_hash", sa.String(length=128), nullable=False, unique=True),
            sa.Column("user_agent", sa.String(length=255), nullable=True),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        )

    indexes = _indexNames("refresh_tokens")
    if "ix_refresh_tokens_user_id" not in indexes:
        op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"], unique=False)
    if "ix_refresh_tokens_expires_at" not in indexes:
        op.create_index("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"], unique=False)
    if "ix_refresh_tokens_revoked_at" not in indexes:
        op.create_index("ix_refresh_tokens_revoked_at", "refresh_tokens", ["revoked_at"], unique=False)


def downgrade() -> None:
    if "refresh_tokens" not in _tableNames():
        return

    indexes = _indexNames("refresh_tokens")
    if "ix_refresh_tokens_revoked_at" in indexes:
        op.drop_index("ix_refresh_tokens_revoked_at", table_name="refresh_tokens")
    if "ix_refresh_tokens_expires_at" in indexes:
        op.drop_index("ix_refresh_tokens_expires_at", table_name="refresh_tokens")
    if "ix_refresh_tokens_user_id" in indexes:
        op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")

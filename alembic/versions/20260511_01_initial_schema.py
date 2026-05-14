"""Initial schema

Revision ID: 20260511_01
Revises:
Create Date: 2026-05-11 20:30:00
"""

from __future__ import annotations

from alembic import op

from APP.Utils.Database.DatabaseConfig import Base, importModels


revision = "20260511_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    importModels()
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    importModels()
    Base.metadata.drop_all(bind=op.get_bind())


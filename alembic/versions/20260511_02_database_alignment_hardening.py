"""Database alignment hardening

Revision ID: 20260511_02
Revises: 20260511_01
Create Date: 2026-05-11 20:40:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260511_02"
down_revision = "20260511_01"
branch_labels = None
depends_on = None


def _getIndexes(tableName: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {index["name"] for index in inspector.get_indexes(tableName)}


def _getUniqueConstraints(tableName: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {constraint["name"] for constraint in inspector.get_unique_constraints(tableName) if constraint.get("name")}


def _getForeignKeys(tableName: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {foreignKey["name"] for foreignKey in inspector.get_foreign_keys(tableName) if foreignKey.get("name")}


def upgrade() -> None:
    indexes = _getIndexes("attendance")
    if "ix_attendance_student_date" not in indexes:
        op.create_index("ix_attendance_student_date", "attendance", ["student_id", "date"], unique=False)

    indexes = _getIndexes("fees")
    if "ix_fees_student_due_date" not in indexes:
        op.create_index("ix_fees_student_due_date", "fees", ["student_id", "due_date"], unique=False)

    indexes = _getIndexes("meeting_room")
    if "ix_meeting_room_course_code" not in indexes:
        op.create_index("ix_meeting_room_course_code", "meeting_room", ["course_code"], unique=False)

    uniqueConstraints = _getUniqueConstraints("users")
    if "uq_users_student_id" not in uniqueConstraints:
        op.create_unique_constraint("uq_users_student_id", "users", ["student_id"])

    foreignKeys = _getForeignKeys("meeting_room")
    if "fk_meeting_room_course" not in foreignKeys:
        op.create_foreign_key("fk_meeting_room_course", "meeting_room", "course", ["course_code"], ["course_code"])

    op.alter_column("attendance", "student_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("attendance", "date", existing_type=sa.Date(), nullable=False)
    op.alter_column("attendance", "status", existing_type=sa.String(length=20), nullable=False)

    op.alter_column("fees", "student_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("fees", "amount", existing_type=sa.Numeric(10, 2), nullable=False)
    op.alter_column("fees", "status", existing_type=sa.String(length=20), nullable=False)
    op.alter_column("fees", "due_date", existing_type=sa.Date(), nullable=False)


def downgrade() -> None:
    op.alter_column("fees", "due_date", existing_type=sa.Date(), nullable=True)
    op.alter_column("fees", "status", existing_type=sa.String(length=20), nullable=True)
    op.alter_column("fees", "amount", existing_type=sa.Numeric(10, 2), nullable=True)
    op.alter_column("fees", "student_id", existing_type=sa.Integer(), nullable=True)

    op.alter_column("attendance", "status", existing_type=sa.String(length=20), nullable=True)
    op.alter_column("attendance", "date", existing_type=sa.Date(), nullable=True)
    op.alter_column("attendance", "student_id", existing_type=sa.Integer(), nullable=True)

    foreignKeys = _getForeignKeys("meeting_room")
    if "fk_meeting_room_course" in foreignKeys:
        op.drop_constraint("fk_meeting_room_course", "meeting_room", type_="foreignkey")

    uniqueConstraints = _getUniqueConstraints("users")
    if "uq_users_student_id" in uniqueConstraints:
        op.drop_constraint("uq_users_student_id", "users", type_="unique")

    indexes = _getIndexes("meeting_room")
    if "ix_meeting_room_course_code" in indexes:
        op.drop_index("ix_meeting_room_course_code", table_name="meeting_room")

    indexes = _getIndexes("fees")
    if "ix_fees_student_due_date" in indexes:
        op.drop_index("ix_fees_student_due_date", table_name="fees")

    indexes = _getIndexes("attendance")
    if "ix_attendance_student_date" in indexes:
        op.drop_index("ix_attendance_student_date", table_name="attendance")

"""V1 identity model and future-ready extensions

Revision ID: 20260514_01
Revises: 20260511_03
Create Date: 2026-05-14 11:15:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260514_01"
down_revision = "20260511_03"
branch_labels = None
depends_on = None


def _bind():
    return op.get_bind()


def _dialect() -> str:
    return _bind().dialect.name


def _tableNames() -> set[str]:
    return set(sa.inspect(_bind()).get_table_names())


def _columnNames(tableName: str) -> set[str]:
    return {column["name"] for column in sa.inspect(_bind()).get_columns(tableName)}


def _indexNames(tableName: str) -> set[str]:
    return {index["name"] for index in sa.inspect(_bind()).get_indexes(tableName)}


def _foreignKeyNames(tableName: str) -> set[str]:
    return {foreignKey["name"] for foreignKey in sa.inspect(_bind()).get_foreign_keys(tableName) if foreignKey.get("name")}


def _execute(sql: str) -> None:
    op.execute(sa.text(sql))


def _generatedCodeSql(prefix: str, idColumn: str) -> str:
    dialect = _dialect()

    if dialect == "mysql":
        return f"CONCAT('{prefix}', LPAD(CAST({idColumn} AS CHAR), 5, '0'))"

    if dialect == "sqlite":
        return f"('{prefix}' || printf('%05d', {idColumn}))"

    return f"('{prefix}' || LPAD(CAST({idColumn} AS TEXT), 5, '0'))"


def _createFutureTables() -> None:
    tables = _tableNames()

    if "assistant_profile" not in tables:
        op.create_table(
            "assistant_profile",
            sa.Column("assistant_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("scope_type", sa.String(length=30), nullable=False),
            sa.Column("scope_ref", sa.String(length=100), nullable=True),
            sa.Column("system_prompt", sa.Text(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        )

    if "chat_session" not in tables:
        op.create_table(
            "chat_session",
            sa.Column("chat_session_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("assistant_id", sa.Integer(), sa.ForeignKey("assistant_profile.assistant_id"), nullable=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
            sa.Column("context_type", sa.String(length=30), nullable=False),
            sa.Column("context_ref", sa.String(length=100), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        )

    if "chat_message" not in tables:
        op.create_table(
            "chat_message",
            sa.Column("chat_message_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("chat_session_id", sa.Integer(), sa.ForeignKey("chat_session.chat_session_id"), nullable=False),
            sa.Column("sender_type", sa.String(length=20), nullable=False),
            sa.Column("sender_user_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=True),
            sa.Column("message_text", sa.Text(), nullable=False),
            sa.Column("message_metadata_json", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        )

    if "knowledge_document" not in tables:
        op.create_table(
            "knowledge_document",
            sa.Column("document_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("source_type", sa.String(length=30), nullable=False),
            sa.Column("scope_type", sa.String(length=30), nullable=False),
            sa.Column("scope_ref", sa.String(length=100), nullable=True),
            sa.Column("storage_path", sa.String(length=255), nullable=True),
            sa.Column("ingestion_status", sa.String(length=30), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column("summary", sa.Text(), nullable=True),
        )

    if "knowledge_chunk" not in tables:
        op.create_table(
            "knowledge_chunk",
            sa.Column("chunk_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("document_id", sa.Integer(), sa.ForeignKey("knowledge_document.document_id"), nullable=False),
            sa.Column("chunk_text", sa.Text(), nullable=False),
            sa.Column("embedding_key", sa.String(length=255), nullable=True),
            sa.Column("vector_ref", sa.String(length=255), nullable=True),
            sa.Column("chunk_order", sa.Integer(), nullable=False),
        )

    if "meeting_recording" not in tables:
        op.create_table(
            "meeting_recording",
            sa.Column("recording_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("meeting_room.meeting_id"), nullable=False),
            sa.Column("storage_path", sa.String(length=255), nullable=True),
            sa.Column("duration_seconds", sa.Integer(), nullable=True),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        )

    if "meeting_artifact" not in tables:
        op.create_table(
            "meeting_artifact",
            sa.Column("artifact_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("meeting_room.meeting_id"), nullable=False),
            sa.Column("artifact_type", sa.String(length=30), nullable=False),
            sa.Column("storage_path", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        )

    if "registration_challenge" not in tables:
        op.create_table(
            "registration_challenge",
            sa.Column("challenge_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("role", sa.String(length=20), nullable=False),
            sa.Column("login_id", sa.String(length=50), nullable=False),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("student.student_id"), nullable=True),
            sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("teacher.teacher_id"), nullable=True),
            sa.Column("staff_id", sa.Integer(), sa.ForeignKey("staff.staff_id"), nullable=True),
            sa.Column("token_hash", sa.String(length=128), nullable=False, unique=True),
            sa.Column("verified_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("user_agent", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        )

    indexes = _indexNames("registration_challenge")
    if "ix_registration_challenge_login_id" not in indexes:
        op.create_index("ix_registration_challenge_login_id", "registration_challenge", ["login_id"], unique=False)
    if "ix_registration_challenge_expires_at" not in indexes:
        op.create_index("ix_registration_challenge_expires_at", "registration_challenge", ["expires_at"], unique=False)


def upgrade() -> None:
    tables = _tableNames()

    if "users" in tables:
        columns = _columnNames("users")
        if "login_id" not in columns:
            op.add_column("users", sa.Column("login_id", sa.String(length=50), nullable=True))
        if "teacher_id" not in columns:
            op.add_column("users", sa.Column("teacher_id", sa.Integer(), nullable=True))
        if "staff_id" not in columns:
            op.add_column("users", sa.Column("staff_id", sa.Integer(), nullable=True))
        if "account_status" not in columns:
            op.add_column("users", sa.Column("account_status", sa.String(length=20), nullable=True))
        if "registered_at" not in columns:
            op.add_column("users", sa.Column("registered_at", sa.DateTime(timezone=True), nullable=True))
        if "last_login_at" not in columns:
            op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))

    if "student" in tables and "student_code" not in _columnNames("student"):
        op.add_column("student", sa.Column("student_code", sa.String(length=50), nullable=True))
    if "teacher" in tables and "teacher_code" not in _columnNames("teacher"):
        op.add_column("teacher", sa.Column("teacher_code", sa.String(length=50), nullable=True))
    if "staff" in tables and "staff_code" not in _columnNames("staff"):
        op.add_column("staff", sa.Column("staff_code", sa.String(length=50), nullable=True))

    if "meeting_room" in tables:
        meetingColumns = _columnNames("meeting_room")
        if "room_type" not in meetingColumns:
            op.add_column("meeting_room", sa.Column("room_type", sa.String(length=20), nullable=True))
        if "visibility" not in meetingColumns:
            op.add_column("meeting_room", sa.Column("visibility", sa.String(length=20), nullable=True))
        if "host_user_id" not in meetingColumns:
            op.add_column("meeting_room", sa.Column("host_user_id", sa.Integer(), nullable=True))
        if "provider_room_ref" not in meetingColumns:
            op.add_column("meeting_room", sa.Column("provider_room_ref", sa.String(length=255), nullable=True))
        if "recording_enabled" not in meetingColumns:
            op.add_column("meeting_room", sa.Column("recording_enabled", sa.Boolean(), nullable=True))
        if "settings_json" not in meetingColumns:
            op.add_column("meeting_room", sa.Column("settings_json", sa.JSON(), nullable=True))

    if "users" in tables:
        _execute(
            """
            UPDATE users
            SET student_id = (
                SELECT student.student_id
                FROM student
                WHERE lower(student.email) = lower(users.email)
            )
            WHERE student_id IS NULL
              AND lower(role) = 'student'
              AND EXISTS (
                  SELECT 1
                  FROM student
                  WHERE lower(student.email) = lower(users.email)
              )
            """
        )
        _execute(
            """
            UPDATE users
            SET teacher_id = (
                SELECT teacher.teacher_id
                FROM teacher
                WHERE lower(teacher.email) = lower(users.email)
            )
            WHERE teacher_id IS NULL
              AND lower(role) = 'teacher'
              AND EXISTS (
                  SELECT 1
                  FROM teacher
                  WHERE lower(teacher.email) = lower(users.email)
              )
            """
        )
        _execute(
            """
            UPDATE users
            SET staff_id = (
                SELECT staff.staff_id
                FROM staff
                WHERE lower(staff.email) = lower(users.email)
            )
            WHERE staff_id IS NULL
              AND lower(role) = 'staff'
              AND EXISTS (
                  SELECT 1
                  FROM staff
                  WHERE lower(staff.email) = lower(users.email)
              )
            """
        )
        _execute(
            """
            UPDATE users
            SET login_id = UPPER(REPLACE(COALESCE(login_id, username), ' ', ''))
            WHERE login_id IS NULL OR trim(login_id) = ''
            """
        )
        _execute(
            """
            UPDATE users
            SET account_status = 'ACTIVE'
            WHERE account_status IS NULL OR trim(account_status) = ''
            """
        )
        _execute(
            """
            UPDATE users
            SET registered_at = COALESCE(created_at, CURRENT_TIMESTAMP)
            WHERE registered_at IS NULL
            """
        )

    if "student" in tables:
        studentCodeSql = _generatedCodeSql("STU-", "student_id")
        _execute(
            """
            UPDATE student
            SET student_code = (
                SELECT users.login_id
                FROM users
                WHERE users.student_id = student.student_id
            )
            WHERE (student_code IS NULL OR trim(student_code) = '')
              AND EXISTS (
                  SELECT 1
                  FROM users
                  WHERE users.student_id = student.student_id
              )
            """
        )
        _execute(
            f"""
            UPDATE student
            SET student_code = {studentCodeSql}
            WHERE student_code IS NULL OR trim(student_code) = ''
            """
        )

    if "teacher" in tables:
        teacherCodeSql = _generatedCodeSql("TCH-", "teacher_id")
        _execute(
            """
            UPDATE teacher
            SET teacher_code = (
                SELECT users.login_id
                FROM users
                WHERE users.teacher_id = teacher.teacher_id
            )
            WHERE (teacher_code IS NULL OR trim(teacher_code) = '')
              AND EXISTS (
                  SELECT 1
                  FROM users
                  WHERE users.teacher_id = teacher.teacher_id
              )
            """
        )
        _execute(
            f"""
            UPDATE teacher
            SET teacher_code = {teacherCodeSql}
            WHERE teacher_code IS NULL OR trim(teacher_code) = ''
            """
        )

    if "staff" in tables:
        staffCodeSql = _generatedCodeSql("STF-", "staff_id")
        _execute(
            """
            UPDATE staff
            SET staff_code = (
                SELECT users.login_id
                FROM users
                WHERE users.staff_id = staff.staff_id
            )
            WHERE (staff_code IS NULL OR trim(staff_code) = '')
              AND EXISTS (
                  SELECT 1
                  FROM users
                  WHERE users.staff_id = staff.staff_id
              )
            """
        )
        _execute(
            f"""
            UPDATE staff
            SET staff_code = {staffCodeSql}
            WHERE staff_code IS NULL OR trim(staff_code) = ''
            """
        )

    if "meeting_room" in tables:
        _execute(
            """
            UPDATE meeting_room
            SET room_type = COALESCE(room_type, 'class'),
                visibility = COALESCE(
                    visibility,
                    CASE
                        WHEN audience_type = 'Course' THEN 'course'
                        WHEN audience_type = 'InviteOnly' THEN 'invite_only'
                        ELSE 'public_internal'
                    END
                ),
                host_user_id = COALESCE(host_user_id, created_by_user_id),
                provider_room_ref = COALESCE(provider_room_ref, room_name),
                recording_enabled = COALESCE(recording_enabled, 0)
            """
        )

    if _dialect() != "sqlite":
        if "users" in tables:
            foreignKeys = _foreignKeyNames("users")
            if "fk_users_teacher_id" not in foreignKeys:
                op.create_foreign_key("fk_users_teacher_id", "users", "teacher", ["teacher_id"], ["teacher_id"])
            if "fk_users_staff_id" not in foreignKeys:
                op.create_foreign_key("fk_users_staff_id", "users", "staff", ["staff_id"], ["staff_id"])
            op.alter_column("users", "login_id", existing_type=sa.String(length=50), nullable=False)
            op.alter_column("users", "account_status", existing_type=sa.String(length=20), nullable=False)

        if "student" in tables:
            op.alter_column("student", "student_code", existing_type=sa.String(length=50), nullable=False)
        if "teacher" in tables:
            op.alter_column("teacher", "teacher_code", existing_type=sa.String(length=50), nullable=False)
        if "staff" in tables:
            op.alter_column("staff", "staff_code", existing_type=sa.String(length=50), nullable=False)
        if "meeting_room" in tables:
            foreignKeys = _foreignKeyNames("meeting_room")
            if "fk_meeting_room_host_user" not in foreignKeys:
                op.create_foreign_key("fk_meeting_room_host_user", "meeting_room", "users", ["host_user_id"], ["user_id"])
            op.alter_column("meeting_room", "room_type", existing_type=sa.String(length=20), nullable=False)
            op.alter_column("meeting_room", "visibility", existing_type=sa.String(length=20), nullable=False)
            op.alter_column("meeting_room", "recording_enabled", existing_type=sa.Boolean(), nullable=False)

    if "users" in tables:
        indexes = _indexNames("users")
        if "ix_users_login_id" not in indexes:
            op.create_index("ix_users_login_id", "users", ["login_id"], unique=True)
        if "ix_users_teacher_id" not in indexes:
            op.create_index("ix_users_teacher_id", "users", ["teacher_id"], unique=True)
        if "ix_users_staff_id" not in indexes:
            op.create_index("ix_users_staff_id", "users", ["staff_id"], unique=True)

    if "student" in tables and "ix_student_student_code" not in _indexNames("student"):
        op.create_index("ix_student_student_code", "student", ["student_code"], unique=True)
    if "teacher" in tables and "ix_teacher_teacher_code" not in _indexNames("teacher"):
        op.create_index("ix_teacher_teacher_code", "teacher", ["teacher_code"], unique=True)
    if "staff" in tables and "ix_staff_staff_code" not in _indexNames("staff"):
        op.create_index("ix_staff_staff_code", "staff", ["staff_code"], unique=True)

    if "meeting_room" in tables:
        indexes = _indexNames("meeting_room")
        if "ix_meeting_room_host_user_id" not in indexes:
            op.create_index("ix_meeting_room_host_user_id", "meeting_room", ["host_user_id"], unique=False)

    _createFutureTables()


def downgrade() -> None:
    tables = _tableNames()

    if "registration_challenge" in tables:
        indexes = _indexNames("registration_challenge")
        if "ix_registration_challenge_expires_at" in indexes:
            op.drop_index("ix_registration_challenge_expires_at", table_name="registration_challenge")
        if "ix_registration_challenge_login_id" in indexes:
            op.drop_index("ix_registration_challenge_login_id", table_name="registration_challenge")
        op.drop_table("registration_challenge")

    if "meeting_artifact" in tables:
        op.drop_table("meeting_artifact")
    if "meeting_recording" in tables:
        op.drop_table("meeting_recording")
    if "knowledge_chunk" in tables:
        op.drop_table("knowledge_chunk")
    if "knowledge_document" in tables:
        op.drop_table("knowledge_document")
    if "chat_message" in tables:
        op.drop_table("chat_message")
    if "chat_session" in tables:
        op.drop_table("chat_session")
    if "assistant_profile" in tables:
        op.drop_table("assistant_profile")

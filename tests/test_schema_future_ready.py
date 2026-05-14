from __future__ import annotations

import unittest

from sqlalchemy import inspect

from APP.Utils.Database.DatabaseConfig import getEngine
from tests.test_support import setup_test_environment, teardown_test_environment


class FutureReadySchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.main_application, self.original_env = setup_test_environment()

    def tearDown(self) -> None:
        teardown_test_environment(self.original_env)

    def test_v1_and_future_ready_tables_and_columns_exist(self) -> None:
        inspector = inspect(getEngine())
        tables = set(inspector.get_table_names())

        self.assertTrue({"registration_challenge", "assistant_profile", "chat_session", "chat_message", "knowledge_document", "knowledge_chunk", "meeting_recording", "meeting_artifact"}.issubset(tables))

        user_columns = {column["name"] for column in inspector.get_columns("users")}
        self.assertTrue({"login_id", "teacher_id", "staff_id", "account_status", "registered_at", "last_login_at"}.issubset(user_columns))

        student_columns = {column["name"] for column in inspector.get_columns("student")}
        teacher_columns = {column["name"] for column in inspector.get_columns("teacher")}
        staff_columns = {column["name"] for column in inspector.get_columns("staff")}
        self.assertIn("student_code", student_columns)
        self.assertIn("teacher_code", teacher_columns)
        self.assertIn("staff_code", staff_columns)

        meeting_columns = {column["name"] for column in inspector.get_columns("meeting_room")}
        self.assertTrue({"room_type", "visibility", "host_user_id", "provider_room_ref", "recording_enabled", "settings_json"}.issubset(meeting_columns))


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import unittest

from APP.CMS_BASICS.Login_resister.AuthDTO import LoginRequest, RegisterCheckRequest, RegisterCompleteRequest, RefreshRequest, LogoutRequest
from APP.Utils.Database.DatabaseConfig import sessionContext
from tests.test_support import create_auth_service, seed_profiles, setup_test_environment, teardown_test_environment


class AuthV1RegistrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.main_application, self.original_env = setup_test_environment()

    def tearDown(self) -> None:
        teardown_test_environment(self.original_env)

    def test_student_registration_and_session_flow(self) -> None:
        seeded = seed_profiles()

        with sessionContext() as session:
            auth_service = create_auth_service(session)
            eligibility = auth_service.registerCheck(
                RegisterCheckRequest(role="Student", loginId=seeded.studentOneCode.lower(), dob="2004-08-22"),
            )
            eligibility_payload = eligibility.model_dump(mode="json")
            self.assertEqual(eligibility_payload["loginId"], seeded.studentOneCode)
            self.assertEqual(eligibility_payload["profileType"], "Student")
            self.assertEqual(eligibility_payload["profileId"], seeded.studentOneId)
            self.assertEqual(eligibility_payload["profileSummary"]["maskedEmail"], "ro*********@example.com")

            completion = auth_service.registerComplete(
                RegisterCompleteRequest(registrationToken=eligibility_payload["registrationToken"], password="Student12345"),
            )
            completion_payload = completion.model_dump(mode="json")
            self.assertEqual(completion_payload["loginId"], seeded.studentOneCode)
            self.assertEqual(completion_payload["studentId"], seeded.studentOneId)
            self.assertEqual(completion_payload["profileType"], "Student")
            self.assertEqual(completion_payload["profileId"], seeded.studentOneId)
            self.assertEqual(completion_payload["dashboard"]["type"], "student")

            with self.assertRaises(Exception) as repeated:
                auth_service.registerComplete(
                    RegisterCompleteRequest(registrationToken=eligibility_payload["registrationToken"], password="Student12345"),
                )
            self.assertEqual(getattr(repeated.exception, "status_code", None), 401)

            login = auth_service.login(LoginRequest(loginId=seeded.studentOneCode.lower(), password="Student12345"))
            login_payload = login.model_dump(mode="json")
            self.assertEqual(login_payload["loginId"], seeded.studentOneCode)

            refresh = auth_service.refresh(RefreshRequest(refreshToken=login_payload["refreshToken"]))
            refresh_payload = refresh.model_dump(mode="json")
            self.assertIn("accessToken", refresh_payload)

            auth_service.logout(LogoutRequest(refreshToken=refresh_payload["refreshToken"]))

            with self.assertRaises(Exception) as rejected_refresh:
                auth_service.refresh(RefreshRequest(refreshToken=refresh_payload["refreshToken"]))
            self.assertEqual(getattr(rejected_refresh.exception, "status_code", None), 401)

    def test_teacher_and_staff_can_self_register(self) -> None:
        seeded = seed_profiles()

        with sessionContext() as session:
            auth_service = create_auth_service(session)
            teacher_check = auth_service.registerCheck(
                RegisterCheckRequest(role="Teacher", loginId=seeded.teacherOneCode, dob="1988-04-12"),
            )
            teacher_complete = auth_service.registerComplete(
                RegisterCompleteRequest(registrationToken=teacher_check.registrationToken, password="Teacher12345"),
            )
            self.assertEqual(teacher_complete.teacherId, seeded.teacherOneId)
            self.assertEqual(teacher_complete.profileType, "Teacher")

            staff_check = auth_service.registerCheck(
                RegisterCheckRequest(role="Staff", loginId=seeded.staffOneCode, dob="1990-02-14"),
            )
            staff_complete = auth_service.registerComplete(
                RegisterCompleteRequest(registrationToken=staff_check.registrationToken, password="Staff12345"),
            )
            self.assertEqual(staff_complete.staffId, seeded.staffOneId)
            self.assertEqual(staff_complete.profileType, "Staff")

    def test_registration_rejects_missing_records_wrong_dob_and_already_linked_profiles(self) -> None:
        seeded = seed_profiles()

        with sessionContext() as session:
            auth_service = create_auth_service(session)

            with self.assertRaises(Exception) as missing:
                auth_service.registerCheck(RegisterCheckRequest(role="Student", loginId="STU-99999", dob="2004-08-22"))
            self.assertEqual(getattr(missing.exception, "status_code", None), 404)

            with self.assertRaises(Exception) as wrong_dob:
                auth_service.registerCheck(RegisterCheckRequest(role="Teacher", loginId=seeded.teacherOneCode, dob="1988-04-13"))
            self.assertEqual(getattr(wrong_dob.exception, "status_code", None), 400)

            first_check = auth_service.registerCheck(
                RegisterCheckRequest(role="Student", loginId=seeded.studentTwoCode, dob="2004-10-09"),
            )
            completed = auth_service.registerComplete(
                RegisterCompleteRequest(registrationToken=first_check.registrationToken, password="Student12345"),
            )
            self.assertEqual(completed.studentId, seeded.studentTwoId)

            with self.assertRaises(Exception) as linked_again:
                auth_service.registerCheck(RegisterCheckRequest(role="Student", loginId=seeded.studentTwoCode, dob="2004-10-09"))
            self.assertEqual(getattr(linked_again.exception, "status_code", None), 400)


if __name__ == "__main__":
    unittest.main()

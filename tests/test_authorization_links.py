from __future__ import annotations

import unittest

from APP.CMS_BASICS.Login_resister.AuthDTO import RegisterCheckRequest, RegisterCompleteRequest
from APP.CMS_BASICS.Login_resister.UserRepository import UserRepository
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository
from APP.CMS_BASICS.Teacher.TeacherRepository import TeacherRepository
from APP.Utils.Database.DatabaseConfig import sessionContext
from APP.CMS_BASICS.dashbordbyusers.LoginDashboardService import LoginDashboardService
from tests.test_support import create_auth_service, create_authorization_service, seed_profiles, setup_test_environment, teardown_test_environment


class AuthorizationLinkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.main_application, self.original_env = setup_test_environment()

    def tearDown(self) -> None:
        teardown_test_environment(self.original_env)

    def register_user(self, role: str, login_id: str, dob: str, password: str) -> dict:
        with sessionContext() as session:
            auth_service = create_auth_service(session)
            eligibility = auth_service.registerCheck(RegisterCheckRequest(role=role, loginId=login_id, dob=dob))
            completion = auth_service.registerComplete(
                RegisterCompleteRequest(registrationToken=eligibility.registrationToken, password=password),
            )
            return completion.model_dump(mode="json")

    def test_student_access_uses_direct_profile_link_not_email_matching(self) -> None:
        seeded = seed_profiles()

        student_payload = self.register_user("Student", seeded.studentOneCode, "2004-08-22", "Student12345")

        with sessionContext() as session:
            user = UserRepository(session).findById(student_payload["userId"])
            assert user is not None
            user.email = seeded.studentTwoEmail
            session.add(user)

        with sessionContext() as session:
            authorization_service = create_authorization_service(session)
            current_user = UserRepository(session).findById(student_payload["userId"])
            own_student = StudentRepository(session).findById(seeded.studentOneId)
            other_student = StudentRepository(session).findById(seeded.studentTwoId)
            assert current_user is not None
            assert own_student is not None
            assert other_student is not None

            resolved_student = authorization_service.requireCurrentStudent(current_user)
            self.assertEqual(resolved_student.studentId, seeded.studentOneId)
            self.assertTrue(authorization_service.canAccessStudent(current_user, own_student))
            self.assertFalse(authorization_service.canAccessStudent(current_user, other_student))
            self.assertFalse(authorization_service.canAccessFeeStudent(current_user, other_student))

    def test_teacher_and_staff_authorization_uses_linked_profiles(self) -> None:
        seeded = seed_profiles()

        teacher_payload = self.register_user("Teacher", seeded.teacherOneCode, "1988-04-12", "Teacher12345")
        staff_payload = self.register_user("Staff", seeded.staffOneCode, "1990-02-14", "Staff12345")

        with sessionContext() as session:
            teacher_user = UserRepository(session).findById(teacher_payload["userId"])
            staff_user = UserRepository(session).findById(staff_payload["userId"])
            other_teacher = TeacherRepository(session).findById(seeded.teacherTwoId)
            assert teacher_user is not None
            assert staff_user is not None
            assert other_teacher is not None

            teacher_user.email = "teacher.override@example.com"
            session.add(teacher_user)

        with sessionContext() as session:
            authorization_service = create_authorization_service(session)
            dashboard_service = LoginDashboardService(session)
            teacher_user = UserRepository(session).findById(teacher_payload["userId"])
            staff_user = UserRepository(session).findById(staff_payload["userId"])
            own_teacher = TeacherRepository(session).findById(seeded.teacherOneId)
            other_teacher = TeacherRepository(session).findById(seeded.teacherTwoId)
            assert teacher_user is not None
            assert staff_user is not None
            assert own_teacher is not None
            assert other_teacher is not None

            resolved_teacher = authorization_service.requireCurrentTeacher(teacher_user)
            self.assertEqual(resolved_teacher.teacherId, seeded.teacherOneId)
            self.assertTrue(authorization_service.canAccessTeacher(teacher_user, own_teacher))
            self.assertFalse(authorization_service.canAccessTeacher(teacher_user, other_teacher))

            staff_profile = authorization_service.requireCurrentStaff(staff_user)
            self.assertEqual(staff_profile.staffId, seeded.staffOneId)
            authorization_service.ensureAdminOrStaff(staff_user)

            teacher_dashboard = dashboard_service.getTeacherDashboard(teacher_user)
            self.assertEqual(teacher_dashboard["teacher"]["teacherId"], seeded.teacherOneId)


if __name__ == "__main__":
    unittest.main()

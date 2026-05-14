from __future__ import annotations

import importlib
import os
from dataclasses import dataclass
from datetime import date

from APP.CMS_BASICS.Login_resister.AuthService import AuthService
from APP.CMS_BASICS.Login_resister.JwtUtil import JwtUtil
from APP.CMS_BASICS.Login_resister.RefreshTokenRepository import RefreshTokenRepository
from APP.CMS_BASICS.Login_resister.RegistrationChallengeRepository import RegistrationChallengeRepository
from APP.CMS_BASICS.Login_resister.UserRepository import UserRepository
from APP.CMS_BASICS.Staff.StaffRepository import StaffRepository
from APP.CMS_BASICS.Course.Course import Course
from APP.CMS_BASICS.Staff.Staff import Staff
from APP.CMS_BASICS.Student.Student import Student
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository
from APP.CMS_BASICS.Teacher.Teacher import Teacher
from APP.CMS_BASICS.Teacher.TeacherRepository import TeacherRepository
from APP.CMS_BASICS.dashbordbyusers.LoginDashboardService import LoginDashboardService
from APP.Utils.Config.AppConfig import clearSettingsCache
from APP.Utils.Database.DatabaseConfig import initializeDatabase, resetDatabaseState, sessionContext
from APP.Utils.Security.AuthorizationService import AuthorizationService
from APP.Utils.Security.LoginRateLimiter import loginRateLimiter


@dataclass
class SeededProfiles:
    courseCode: str
    studentOneId: int
    studentOneCode: str
    studentTwoId: int
    studentTwoCode: str
    studentTwoEmail: str
    teacherOneId: int
    teacherOneCode: str
    teacherTwoId: int
    teacherTwoCode: str
    staffOneId: int
    staffOneCode: str


def setup_test_environment() -> tuple[object, dict[str, str]]:
    original_env = os.environ.copy()
    os.environ.update(
        {
            "APP_ENV": "test",
            "APP_VERSION": "test-build",
            "DB_URL": "sqlite+pysqlite:///:memory:",
            "DOCS_ENABLED": "false",
            "RUN_MIGRATIONS_ON_STARTUP": "false",
            "AUTO_INITIALIZE_SCHEMA": "true",
            "BOOTSTRAP_ADMIN_ENABLED": "true",
            "BOOTSTRAP_ADMIN_USERNAME": "admin",
            "BOOTSTRAP_ADMIN_PASSWORD": "admin12345",
            "BOOTSTRAP_ADMIN_EMAIL": "admin@example.com",
            "JWT_SECRET": "test-secret-value",
            "CORS_ALLOWED_ORIGIN_PATTERNS": "http://localhost:3000",
            "TRUSTED_HOSTS": "testserver,localhost,127.0.0.1",
            "LOGIN_RATE_LIMIT_WINDOW_SECONDS": "300",
            "LOGIN_RATE_LIMIT_MAX_ATTEMPTS": "3",
            "LOGIN_RATE_LIMIT_LOCKOUT_SECONDS": "60",
            "REFRESH_TOKEN_EXPIRATION_DAYS": "7",
            "REGISTRATION_CHALLENGE_EXPIRATION_MINUTES": "15",
        }
    )
    clearSettingsCache()
    resetDatabaseState()
    loginRateLimiter.reset()
    initializeDatabase()

    import MainApplication

    return importlib.reload(MainApplication), original_env


def teardown_test_environment(original_env: dict[str, str]) -> None:
    loginRateLimiter.reset()
    resetDatabaseState()
    clearSettingsCache()
    os.environ.clear()
    os.environ.update(original_env)


def seed_profiles() -> SeededProfiles:
    with sessionContext() as session:
        course = Course()
        course.courseCode = "BCA101"
        course.courseName = "BCA"
        course.courseDescription = "Bachelor of Computer Applications"
        session.add(course)

        student_one = Student()
        student_one.studentCode = "STU-00001"
        student_one.firstName = "Rohit"
        student_one.lastName = "Verma"
        student_one.dob = date(2004, 8, 22)
        student_one.gender = "Male"
        student_one.phoneNumber = "9898989898"
        student_one.email = "rohit.verma@example.com"
        student_one.courseCode = course.courseCode
        student_one.admissionDate = date(2022, 7, 1)
        session.add(student_one)

        student_two = Student()
        student_two.studentCode = "STU-00002"
        student_two.firstName = "Anita"
        student_two.lastName = "Sharma"
        student_two.dob = date(2004, 10, 9)
        student_two.gender = "Female"
        student_two.phoneNumber = "9797979797"
        student_two.email = "anita.sharma@example.com"
        student_two.courseCode = course.courseCode
        student_two.admissionDate = date(2022, 7, 1)
        session.add(student_two)

        teacher_one = Teacher()
        teacher_one.teacherCode = "TCH-00001"
        teacher_one.firstName = "Suman"
        teacher_one.lastName = "Mehta"
        teacher_one.dob = date(1988, 4, 12)
        teacher_one.gender = "Female"
        teacher_one.phoneNumber = "9696969696"
        teacher_one.email = "suman.mehta@example.com"
        teacher_one.hireDate = date(2020, 6, 1)
        teacher_one.department = "Computer Science"
        session.add(teacher_one)

        teacher_two = Teacher()
        teacher_two.teacherCode = "TCH-00002"
        teacher_two.firstName = "Arun"
        teacher_two.lastName = "Nair"
        teacher_two.dob = date(1987, 3, 5)
        teacher_two.gender = "Male"
        teacher_two.phoneNumber = "9595959595"
        teacher_two.email = "arun.nair@example.com"
        teacher_two.hireDate = date(2021, 1, 10)
        teacher_two.department = "Computer Science"
        session.add(teacher_two)

        staff_one = Staff()
        staff_one.staffCode = "STF-00001"
        staff_one.firstName = "Kiran"
        staff_one.lastName = "Patel"
        staff_one.dob = date(1990, 2, 14)
        staff_one.gender = "Male"
        staff_one.phoneNumber = "9494949494"
        staff_one.email = "kiran.patel@example.com"
        staff_one.hireDate = date(2021, 5, 3)
        staff_one.role = "Administration"
        staff_one.department = "Administration"
        session.add(staff_one)

        session.flush()

        return SeededProfiles(
            courseCode=course.courseCode,
            studentOneId=student_one.studentId,
            studentOneCode=student_one.studentCode,
            studentTwoId=student_two.studentId,
            studentTwoCode=student_two.studentCode,
            studentTwoEmail=student_two.email,
            teacherOneId=teacher_one.teacherId,
            teacherOneCode=teacher_one.teacherCode,
            teacherTwoId=teacher_two.teacherId,
            teacherTwoCode=teacher_two.teacherCode,
            staffOneId=staff_one.staffId,
            staffOneCode=staff_one.staffCode,
        )


def create_auth_service(session) -> AuthService:
    return AuthService(
        session,
        UserRepository(session),
        StudentRepository(session),
        TeacherRepository(session),
        StaffRepository(session),
        RegistrationChallengeRepository(session),
        RefreshTokenRepository(session),
        JwtUtil(),
        LoginDashboardService(session),
    )


def create_authorization_service(session) -> AuthorizationService:
    return AuthorizationService(session)

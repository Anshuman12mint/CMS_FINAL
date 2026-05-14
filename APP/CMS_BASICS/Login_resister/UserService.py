from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from APP.CMS_BASICS.Staff.Staff import Staff
from APP.CMS_BASICS.Staff.StaffRepository import StaffRepository
from APP.Utils.Config.SecurityConfig import hashPassword
from APP.CMS_BASICS.Teacher.Teacher import Teacher
from APP.CMS_BASICS.Teacher.TeacherRepository import TeacherRepository
from APP.CMS_BASICS.Student.Student import Student
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository
from APP.CMS_BASICS.Login_resister.User import User
from APP.CMS_BASICS.Login_resister.UserDTO import UserDTO
from APP.CMS_BASICS.Login_resister.UserRepository import UserRepository
from APP.Utils.Helpers import Helpers
from APP.Utils.Validators import Validators


class UserService:
    def __init__(
        self,
        session: Session,
        userRepository: UserRepository,
        studentRepository: StudentRepository,
        teacherRepository: TeacherRepository,
        staffRepository: StaffRepository,
    ) -> None:
        self.session = session
        self.userRepository = userRepository
        self.studentRepository = studentRepository
        self.teacherRepository = teacherRepository
        self.staffRepository = staffRepository

    def getUsers(self, search: str | None = None, role: str | None = None, sortDir: str = "desc") -> list[UserDTO]:
        users = [self.toDto(user) for user in self.userRepository.findAllByOrderByCreatedAtDesc()]
        if Validators.hasText(search):
            query = search.strip().lower()
            users = [
                user
                for user in users
                if query in " ".join([user.loginId or "", user.email or "", user.role or "", user.profileType or ""]).lower()
            ]
        if Validators.hasText(role):
            normalizedRole = role.strip().lower()
            users = [user for user in users if (user.role or "").strip().lower() == normalizedRole]
        return users if (sortDir or "desc").strip().lower() != "asc" else list(reversed(users))

    def getUser(self, userId: int) -> UserDTO:
        return self.toDto(self.findUser(userId))

    def createUser(self, request) -> UserDTO:
        role = Validators.normalizeRequiredChoice(request.role, Validators.USER_ROLES, "role")
        Validators.requireText(request.password, "password")

        user = User()
        self.applyUser(user, request, role, request.password, None)
        return self.toDto(self.userRepository.save(user))

    def updateUser(self, userId: int, request) -> UserDTO:
        user = self.findUser(userId)
        role = Validators.normalizeRequiredChoice(request.role, Validators.USER_ROLES, "role")
        self.applyUser(user, request, role, request.password, user.userId)
        return self.toDto(self.userRepository.save(user))

    def deleteUser(self, userId: int) -> None:
        self.userRepository.delete(self.findUser(userId))

    def findUser(self, userId: int | None) -> User:
        user = self.userRepository.findById(userId)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return user

    def applyUser(self, user: User, request, role: str, password: str | None, currentUserId: int | None) -> None:
        student = self.resolveStudentForUser(role, getattr(request, "studentId", None), currentUserId)
        teacher = self.resolveTeacherForUser(role, getattr(request, "teacherId", None), currentUserId)
        staff = self.resolveStaffForUser(role, getattr(request, "staffId", None), currentUserId)
        loginId = self.resolveLoginIdForUser(role, request, student, teacher, staff)
        email = self.resolveEmailForUser(role, request, student, teacher, staff)
        accountStatus = Validators.normalizeOptionalChoice(getattr(request, "accountStatus", None), Validators.ACCOUNT_STATUSES, "accountStatus") or "ACTIVE"

        if self.userRepository.existsByLoginId(loginId, excludeUserId=currentUserId):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="loginId already exists")
        if self.userRepository.existsByEmail(email.lower(), excludeUserId=currentUserId):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists")

        user.loginId = loginId
        user.legacyUsername = loginId
        user.email = email.lower()
        user.role = role
        user.accountStatus = accountStatus
        user.student = student
        user.studentId = student.studentId if student is not None else None
        user.teacher = teacher
        user.teacherId = teacher.teacherId if teacher is not None else None
        user.staff = staff
        user.staffId = staff.staffId if staff is not None else None
        if Validators.hasText(password):
            user.passwordHash = hashPassword(password)

    def resolveStudentForUser(self, role: str, studentId: int | None, currentUserId: int | None) -> Student | None:
        if role.lower() != "student":
            Validators.require(studentId is None, "studentId can only be linked to Student role")
            return None
        Validators.require(studentId is not None, "studentId is required for Student role")
        student = self.studentRepository.findById(studentId)
        if student is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
        if self.userRepository.existsByStudentId(studentId, excludeUserId=currentUserId):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Student is already linked to another user")
        return student

    def resolveTeacherForUser(self, role: str, teacherId: int | None, currentUserId: int | None) -> Teacher | None:
        if role.lower() != "teacher":
            Validators.require(teacherId is None, "teacherId can only be linked to Teacher role")
            return None
        Validators.require(teacherId is not None, "teacherId is required for Teacher role")
        teacher = self.teacherRepository.findById(teacherId)
        if teacher is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found")
        if self.userRepository.existsByTeacherId(teacherId, excludeUserId=currentUserId):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Teacher is already linked to another user")
        return teacher

    def resolveStaffForUser(self, role: str, staffId: int | None, currentUserId: int | None) -> Staff | None:
        if role.lower() != "staff":
            Validators.require(staffId is None, "staffId can only be linked to Staff role")
            return None
        Validators.require(staffId is not None, "staffId is required for Staff role")
        staff = self.staffRepository.findById(staffId)
        if staff is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff not found")
        if self.userRepository.existsByStaffId(staffId, excludeUserId=currentUserId):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Staff is already linked to another user")
        return staff

    def resolveLoginIdForUser(
        self,
        role: str,
        request,
        student: Student | None,
        teacher: Teacher | None,
        staff: Staff | None,
    ) -> str:
        requestedLoginId = Helpers.normalizeCode(getattr(request, "loginId", None) or getattr(request, "username", None))
        expectedLoginId = None
        if student is not None:
            expectedLoginId = student.studentCode
        elif teacher is not None:
            expectedLoginId = teacher.teacherCode
        elif staff is not None:
            expectedLoginId = staff.staffCode

        if role.lower() == "admin":
            Validators.requireText(requestedLoginId, "loginId")
            assert requestedLoginId is not None
            return requestedLoginId

        Validators.require(expectedLoginId is not None, "A linked profile is required")
        if requestedLoginId is not None and requestedLoginId != expectedLoginId:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="loginId must match the linked profile code")
        return expectedLoginId

    def resolveEmailForUser(
        self,
        role: str,
        request,
        student: Student | None,
        teacher: Teacher | None,
        staff: Staff | None,
    ) -> str:
        requestedEmail = Helpers.trimToNull(getattr(request, "email", None))
        expectedEmail = None
        if student is not None:
            expectedEmail = student.email
        elif teacher is not None:
            expectedEmail = teacher.email
        elif staff is not None:
            expectedEmail = staff.email

        if role.lower() == "admin":
            Validators.requireText(requestedEmail, "email")
            assert requestedEmail is not None
            return requestedEmail.lower()

        Validators.requireText(expectedEmail, "email")
        if requestedEmail is not None and requestedEmail.lower() != expectedEmail.lower():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email must match the linked profile email")
        assert expectedEmail is not None
        return expectedEmail.lower()

    def toDto(self, user: User) -> UserDTO:
        return UserDTO(
            userId=user.userId,
            loginId=user.loginId,
            username=user.loginId,
            email=user.email,
            role=user.role,
            studentId=user.student.studentId if user.student is not None else user.studentId,
            teacherId=user.teacher.teacherId if user.teacher is not None else user.teacherId,
            staffId=user.staff.staffId if user.staff is not None else user.staffId,
            profileType=user.profileType,
            profileId=user.profileId,
            accountStatus=user.accountStatus,
            registeredAt=user.registeredAt,
            lastLoginAt=user.lastLoginAt,
            createdAt=user.createdAt,
        )

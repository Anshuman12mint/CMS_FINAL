from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from APP.CMS_BASICS.Login_resister.AuthDTO import (
    AuthResponseDTO,
    LoginRequest,
    LogoutRequest,
    RegisterCheckRequest,
    RegisterCheckResponse,
    RegisterCompleteRequest,
    RegistrationProfileSummary,
    RefreshRequest,
)
from APP.CMS_BASICS.Login_resister.JwtUtil import JwtUtil
from APP.CMS_BASICS.Login_resister.RefreshToken import RefreshToken
from APP.CMS_BASICS.Login_resister.RefreshTokenRepository import RefreshTokenRepository
from APP.CMS_BASICS.Login_resister.RegistrationChallenge import RegistrationChallenge
from APP.CMS_BASICS.Login_resister.RegistrationChallengeRepository import RegistrationChallengeRepository
from APP.CMS_BASICS.Login_resister.User import User
from APP.CMS_BASICS.Login_resister.UserRepository import UserRepository
from APP.CMS_BASICS.Login_resister.UserService import UserService
from APP.CMS_BASICS.Staff.Staff import Staff
from APP.CMS_BASICS.Staff.StaffRepository import StaffRepository
from APP.CMS_BASICS.Student.Student import Student
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository
from APP.CMS_BASICS.Teacher.Teacher import Teacher
from APP.CMS_BASICS.Teacher.TeacherRepository import TeacherRepository
from APP.CMS_BASICS.dashbordbyusers.LoginDashboardService import LoginDashboardService
from APP.Utils.Config.AppConfig import getSettings, utcNow
from APP.Utils.Config.SecurityConfig import hashPassword, verifyPassword
from APP.Utils.Helpers import Helpers
from APP.Utils.Validators import Validators


class AuthService:
    def __init__(
        self,
        session: Session,
        userRepository: UserRepository,
        studentRepository: StudentRepository,
        teacherRepository: TeacherRepository,
        staffRepository: StaffRepository,
        registrationChallengeRepository: RegistrationChallengeRepository,
        refreshTokenRepository: RefreshTokenRepository,
        jwtUtil: JwtUtil,
        loginDashboardService: LoginDashboardService | None = None,
    ) -> None:
        self.session = session
        self.userRepository = userRepository
        self.studentRepository = studentRepository
        self.teacherRepository = teacherRepository
        self.staffRepository = staffRepository
        self.registrationChallengeRepository = registrationChallengeRepository
        self.refreshTokenRepository = refreshTokenRepository
        self.jwtUtil = jwtUtil
        self.loginDashboardService = loginDashboardService
        self.settings = getSettings()

    def register(self, request, userAgent: str | None = None, ipAddress: str | None = None) -> AuthResponseDTO:
        savedDto = self.userService().createUser(request)
        user = self.userRepository.findById(savedDto.userId)
        if user is None:
            raise RuntimeError("Created user could not be loaded")
        return self.issueSession(user, includeDashboard=False, userAgent=userAgent, ipAddress=ipAddress)

    def registerCheck(self, request: RegisterCheckRequest, userAgent: str | None = None, ipAddress: str | None = None) -> RegisterCheckResponse:
        role = Validators.normalizeRequiredChoice(request.role, Validators.SELF_REGISTRATION_ROLES, "role")
        loginId = Helpers.normalizeCode(request.loginId)
        Validators.requireText(loginId, "loginId")

        profile = self.resolveRegistrationProfile(role, loginId, request.dob)
        profileType, profileId, summary = self.profileSummary(profile, role)
        self.ensureProfileIsAvailable(role, profileId)
        if self.userRepository.existsByEmail(self.profileEmail(profile).lower()):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists")

        now = utcNow()
        tokenValue = secrets.token_urlsafe(48)
        challenge = RegistrationChallenge()
        challenge.role = role
        challenge.loginId = loginId  # type: ignore[assignment]
        challenge.studentId = profile.studentId if isinstance(profile, Student) else None
        challenge.teacherId = profile.teacherId if isinstance(profile, Teacher) else None
        challenge.staffId = profile.staffId if isinstance(profile, Staff) else None
        challenge.tokenHash = self.hashRegistrationToken(tokenValue)  # type: ignore[assignment]
        challenge.verifiedAt = now
        challenge.expiresAt = now + timedelta(minutes=self.settings.registrationChallengeExpirationMinutes)
        challenge.ipAddress = Helpers.trimToNull(ipAddress)
        challenge.userAgent = Helpers.trimToNull(userAgent)
        self.registrationChallengeRepository.save(challenge)
        self.registrationChallengeRepository.deleteExpired(now)

        return RegisterCheckResponse(
            registrationToken=tokenValue,
            loginId=loginId,
            role=role,
            profileType=profileType,
            profileId=profileId,
            profileSummary=summary,
        )

    def registerComplete(
        self,
        request: RegisterCompleteRequest,
        userAgent: str | None = None,
        ipAddress: str | None = None,
    ) -> AuthResponseDTO:
        Validators.requireText(request.registrationToken, "registrationToken")
        Validators.requireText(request.password, "password")

        now = utcNow()
        challenge = self.registrationChallengeRepository.findActiveByTokenHash(self.hashRegistrationToken(request.registrationToken), now)
        if challenge is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Registration token is invalid or expired")

        role = Validators.normalizeRequiredChoice(challenge.role, Validators.SELF_REGISTRATION_ROLES, "role")
        profile = self.resolveChallengeProfile(challenge, role)
        _, profileId, _ = self.profileSummary(profile, role)
        self.ensureProfileIsAvailable(role, profileId)
        if self.userRepository.existsByEmail(self.profileEmail(profile).lower()):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists")

        user = User()
        user.loginId = challenge.loginId
        user.legacyUsername = challenge.loginId
        user.passwordHash = hashPassword(request.password)
        user.email = self.profileEmail(profile).lower()  # type: ignore[assignment]
        user.role = role
        user.accountStatus = "ACTIVE"
        user.registeredAt = now
        self.assignProfile(user, profile)
        savedUser = self.userRepository.save(user)
        self.registrationChallengeRepository.consume(challenge, now)

        return self.issueSession(savedUser, includeDashboard=True, userAgent=userAgent, ipAddress=ipAddress)

    def login(self, request: LoginRequest, userAgent: str | None = None, ipAddress: str | None = None) -> AuthResponseDTO:
        loginId = Helpers.normalizeCode(request.loginId)
        Validators.requireText(loginId, "loginId")
        Validators.requireText(request.password, "password")

        user = self.userRepository.findByLoginId(loginId)
        if user is None or not verifyPassword(request.password, user.passwordHash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid loginId or password")
        self.ensureAccountIsActive(user)

        return self.issueSession(user, includeDashboard=True, userAgent=userAgent, ipAddress=ipAddress)

    def refresh(self, request: RefreshRequest, userAgent: str | None = None, ipAddress: str | None = None) -> AuthResponseDTO:
        Validators.requireText(request.refreshToken, "refreshToken")
        now = utcNow()
        refreshToken = self.refreshTokenRepository.findActiveByTokenHash(self.hashRefreshToken(request.refreshToken), now)
        if refreshToken is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token is invalid or expired")

        user = self.userRepository.findById(refreshToken.userId)
        if user is None:
            self.refreshTokenRepository.revoke(refreshToken, now)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token is invalid or expired")
        self.ensureAccountIsActive(user)

        self.refreshTokenRepository.revoke(refreshToken, now)
        return self.issueSession(user, includeDashboard=True, userAgent=userAgent, ipAddress=ipAddress)

    def logout(self, request: LogoutRequest) -> None:
        Validators.requireText(request.refreshToken, "refreshToken")
        refreshToken = self.refreshTokenRepository.findActiveByTokenHash(self.hashRefreshToken(request.refreshToken), utcNow())
        if refreshToken is not None:
            self.refreshTokenRepository.revoke(refreshToken, utcNow())

    def issueSession(
        self,
        user: User,
        includeDashboard: bool,
        userAgent: str | None = None,
        ipAddress: str | None = None,
    ) -> AuthResponseDTO:
        accessToken = self.jwtUtil.generateToken(user.loginId, user.role)
        refreshTokenValue = secrets.token_urlsafe(48)
        issuedAt = utcNow()
        expiresAt = issuedAt + timedelta(minutes=self.settings.jwtExpirationMinutes)
        user.lastLoginAt = issuedAt
        self.userRepository.save(user)

        refreshToken = RefreshToken()
        refreshToken.userId = user.userId  # type: ignore[assignment]
        refreshToken.tokenHash = self.hashRefreshToken(refreshTokenValue)  # type: ignore[assignment]
        refreshToken.userAgent = Helpers.trimToNull(userAgent)
        refreshToken.ipAddress = Helpers.trimToNull(ipAddress)
        refreshToken.issuedAt = issuedAt
        refreshToken.expiresAt = issuedAt + timedelta(days=self.settings.refreshTokenExpirationDays)
        self.refreshTokenRepository.save(refreshToken)
        self.refreshTokenRepository.deleteExpired(issuedAt)
        self.refreshTokenRepository.revokeOlderTokens(user.userId, self.settings.maxActiveRefreshTokensPerUser, issuedAt)
        return self.authPayload(
            user,
            accessToken=accessToken,
            refreshToken=refreshTokenValue,
            issuedAt=issuedAt,
            expiresAt=expiresAt,
            includeDashboard=includeDashboard,
        )

    def authPayload(
        self,
        user: User,
        accessToken: str,
        refreshToken: str,
        issuedAt,
        expiresAt,
        includeDashboard: bool = False,
    ) -> AuthResponseDTO:
        dashboard = self.loginDashboardService.getDashboardForUser(user) if includeDashboard and self.loginDashboardService is not None else None
        return AuthResponseDTO(
            token=accessToken,
            accessToken=accessToken,
            refreshToken=refreshToken,
            issuedAt=issuedAt,
            expiresAt=expiresAt,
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
            dashboard=dashboard,
        )

    def hashRefreshToken(self, value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def hashRegistrationToken(self, value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def ensureAccountIsActive(self, user: User) -> None:
        statusValue = (user.accountStatus or "").strip().upper()
        if statusValue == "ACTIVE":
            return
        if statusValue == "LOCKED":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is locked")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    def ensureProfileIsAvailable(self, role: str, profileId: int) -> None:
        normalizedRole = role.strip().lower()
        if normalizedRole == "student" and self.userRepository.existsByStudentId(profileId):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Student is already linked to another user")
        if normalizedRole == "teacher" and self.userRepository.existsByTeacherId(profileId):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Teacher is already linked to another user")
        if normalizedRole == "staff" and self.userRepository.existsByStaffId(profileId):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Staff is already linked to another user")

    def resolveRegistrationProfile(self, role: str, loginId: str, dob) -> Student | Teacher | Staff:
        normalizedRole = role.strip().lower()
        if normalizedRole == "student":
            student = self.studentRepository.findByStudentCode(loginId)
            if student is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student record not found")
            if student.dob != dob:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Date of birth does not match student record")
            return student
        if normalizedRole == "teacher":
            teacher = self.teacherRepository.findByTeacherCode(loginId)
            if teacher is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher record not found")
            if teacher.dob != dob:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Date of birth does not match teacher record")
            return teacher
        staff = self.staffRepository.findByStaffCode(loginId)
        if staff is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff record not found")
        if staff.dob != dob:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Date of birth does not match staff record")
        return staff

    def resolveChallengeProfile(self, challenge: RegistrationChallenge, role: str) -> Student | Teacher | Staff:
        normalizedRole = role.strip().lower()
        if normalizedRole == "student":
            student = self.studentRepository.findById(challenge.studentId)
            if student is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student record not found")
            return student
        if normalizedRole == "teacher":
            teacher = self.teacherRepository.findById(challenge.teacherId)
            if teacher is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher record not found")
            return teacher
        staff = self.staffRepository.findById(challenge.staffId)
        if staff is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff record not found")
        return staff

    def profileSummary(self, profile: Student | Teacher | Staff, role: str) -> tuple[str, int, RegistrationProfileSummary]:
        normalizedRole = role.strip().lower()
        if normalizedRole == "student":
            assert isinstance(profile, Student)
            return (
                "Student",
                profile.studentId,
                RegistrationProfileSummary(
                    profileType="Student",
                    profileId=profile.studentId,
                    code=profile.studentCode,
                    fullName=Helpers.fullName(profile.firstName, profile.lastName),
                    maskedEmail=Helpers.maskEmail(profile.email),
                    courseCode=profile.courseCode,
                ),
            )
        if normalizedRole == "teacher":
            assert isinstance(profile, Teacher)
            return (
                "Teacher",
                profile.teacherId,
                RegistrationProfileSummary(
                    profileType="Teacher",
                    profileId=profile.teacherId,
                    code=profile.teacherCode,
                    fullName=Helpers.fullName(profile.firstName, profile.lastName),
                    maskedEmail=Helpers.maskEmail(profile.email),
                    department=profile.department,
                ),
            )
        assert isinstance(profile, Staff)
        return (
            "Staff",
            profile.staffId,
            RegistrationProfileSummary(
                profileType="Staff",
                profileId=profile.staffId,
                code=profile.staffCode,
                fullName=Helpers.fullName(profile.firstName, profile.lastName),
                maskedEmail=Helpers.maskEmail(profile.email),
                department=profile.department,
            ),
        )

    def profileEmail(self, profile: Student | Teacher | Staff) -> str:
        if isinstance(profile, Student):
            return profile.email
        if isinstance(profile, Teacher):
            return profile.email
        return profile.email

    def assignProfile(self, user: User, profile: Student | Teacher | Staff) -> None:
        user.student = profile if isinstance(profile, Student) else None
        user.studentId = profile.studentId if isinstance(profile, Student) else None
        user.teacher = profile if isinstance(profile, Teacher) else None
        user.teacherId = profile.teacherId if isinstance(profile, Teacher) else None
        user.staff = profile if isinstance(profile, Staff) else None
        user.staffId = profile.staffId if isinstance(profile, Staff) else None

    def userService(self) -> UserService:
        return UserService(
            self.session,
            self.userRepository,
            self.studentRepository,
            self.teacherRepository,
            self.staffRepository,
        )

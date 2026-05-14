from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from APP.CMS_BASICS.Login_resister.AuthDTO import (
    AuthResponseDTO,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterCheckRequest,
    RegisterCheckResponse,
    RegisterCompleteRequest,
    RegisterRequest,
)
from APP.CMS_BASICS.Login_resister.AuthService import AuthService
from APP.CMS_BASICS.Login_resister.JwtUtil import JwtUtil
from APP.CMS_BASICS.Login_resister.RefreshTokenRepository import RefreshTokenRepository
from APP.CMS_BASICS.Login_resister.RegistrationChallengeRepository import RegistrationChallengeRepository
from APP.CMS_BASICS.dashbordbyusers.LoginDashboardService import LoginDashboardService
from APP.CMS_BASICS.Staff.StaffRepository import StaffRepository
from APP.Utils.Config.SecurityConfig import requireRoles
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.Utils.Security.LoginRateLimiter import loginRateLimiter
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository
from APP.CMS_BASICS.Teacher.TeacherRepository import TeacherRepository
from APP.CMS_BASICS.Login_resister.UserRepository import UserRepository

router = APIRouter(prefix="/api/auth", tags=["auth"])


def getAuthService(session: Session = Depends(getDbSession)) -> AuthService:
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


@router.post("/login", response_model=AuthResponseDTO)
def login(request: LoginRequest, httpRequest: Request, authService: AuthService = Depends(getAuthService)) -> AuthResponseDTO:
    rateLimitKey = buildRateLimitKey(request.loginId or request.username or "", httpRequest)
    loginRateLimiter.ensureAllowed(rateLimitKey)
    try:
        response = authService.login(
            request,
            userAgent=httpRequest.headers.get("user-agent"),
            ipAddress=httpRequest.client.host if httpRequest.client is not None else None,
        )
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            loginRateLimiter.recordFailure(rateLimitKey)
        raise
    loginRateLimiter.recordSuccess(rateLimitKey)
    return response


@router.post("/register", response_model=AuthResponseDTO, status_code=status.HTTP_201_CREATED, dependencies=[Depends(requireRoles("Admin"))])
def register(request: RegisterRequest, httpRequest: Request, authService: AuthService = Depends(getAuthService)) -> AuthResponseDTO:
    return authService.register(
        request,
        userAgent=httpRequest.headers.get("user-agent"),
        ipAddress=httpRequest.client.host if httpRequest.client is not None else None,
    )


@router.post("/register/check", response_model=RegisterCheckResponse)
def registerCheck(
    request: RegisterCheckRequest,
    httpRequest: Request,
    authService: AuthService = Depends(getAuthService),
) -> RegisterCheckResponse:
    return authService.registerCheck(
        request,
        userAgent=httpRequest.headers.get("user-agent"),
        ipAddress=httpRequest.client.host if httpRequest.client is not None else None,
    )


@router.post("/register/complete", response_model=AuthResponseDTO, status_code=status.HTTP_201_CREATED)
def registerComplete(
    request: RegisterCompleteRequest,
    httpRequest: Request,
    authService: AuthService = Depends(getAuthService),
) -> AuthResponseDTO:
    return authService.registerComplete(
        request,
        userAgent=httpRequest.headers.get("user-agent"),
        ipAddress=httpRequest.client.host if httpRequest.client is not None else None,
    )


@router.post("/refresh", response_model=AuthResponseDTO)
def refresh(request: RefreshRequest, httpRequest: Request, authService: AuthService = Depends(getAuthService)) -> AuthResponseDTO:
    return authService.refresh(
        request,
        userAgent=httpRequest.headers.get("user-agent"),
        ipAddress=httpRequest.client.host if httpRequest.client is not None else None,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: LogoutRequest, authService: AuthService = Depends(getAuthService)) -> None:
    authService.logout(request)


def buildRateLimitKey(username: str, request: Request) -> str:
    normalizedUsername = (username or "").strip().lower()
    remoteAddress = request.client.host if request.client is not None else "unknown"
    return f"{normalizedUsername}|{remoteAddress}"

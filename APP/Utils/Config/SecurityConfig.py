from __future__ import annotations

from collections.abc import Callable
import logging

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from APP.CMS_BASICS.Login_resister.JwtAuthenticationFilter import JwtAuthenticationFilter
from APP.CMS_BASICS.Login_resister.JwtUtil import JwtUtil
from APP.Utils.Api.ApiSchemas import ErrorResponse
from APP.Utils.Api.ApplicationMiddleware import RequestContextMiddleware, SecurityHeadersMiddleware
from APP.Utils.Config.AppConfig import getSettings
from APP.Utils.Database.DatabaseConfig import getDbSession


bearerScheme = HTTPBearer(auto_error=False)
passwordEncoder = CryptContext(schemes=["bcrypt"], deprecated="auto")
logger = logging.getLogger(__name__)


def _requestIdFrom(request: Request) -> str | None:
    return getattr(request.state, "requestId", None)


def _errorPayload(statusCode: int, code: str, message: str, request: Request) -> dict[str, object]:
    return ErrorResponse(
        status=statusCode,
        code=code,
        message=message,
        requestId=_requestIdFrom(request),
    ).model_dump(exclude_none=True)


def configureSecurity(app: FastAPI) -> None:
    settings = getSettings()
    if settings.trustedHostsList:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trustedHostsList)
    app.add_middleware(RequestContextMiddleware, requestIdHeaderName=settings.requestIdHeaderName)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[],
        allow_origin_regex=settings.allowedOriginRegex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Authorization"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1024)

    @app.exception_handler(HTTPException)
    async def httpExceptionHandler(request: Request, exc: HTTPException) -> JSONResponse:  # type: ignore[misc]
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        code = {
            400: "bad_request",
            401: "authentication_required",
            403: "access_denied",
            404: "not_found",
            409: "conflict",
            422: "validation_error",
        }.get(exc.status_code, "request_failed")
        return JSONResponse(status_code=exc.status_code, content=_errorPayload(exc.status_code, code, message, request))

    @app.exception_handler(RequestValidationError)
    async def requestValidationExceptionHandler(request: Request, exc: RequestValidationError) -> JSONResponse:
        message = exc.errors()[0].get("msg", "Validation failed") if exc.errors() else "Validation failed"
        return JSONResponse(status_code=422, content=_errorPayload(422, "validation_error", message, request))

    @app.exception_handler(Exception)
    async def unhandledExceptionHandler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_exception request_id=%s path=%s", _requestIdFrom(request), request.url.path)
        return JSONResponse(status_code=500, content=_errorPayload(500, "internal_server_error", "Internal server error", request))


def hashPassword(password: str) -> str:
    return passwordEncoder.hash(password)


def verifyPassword(rawPassword: str, passwordHash: str) -> bool:
    return passwordEncoder.verify(rawPassword, passwordHash)


def getOptionalCurrentUser(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearerScheme),
    session: Session = Depends(getDbSession),
):
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    return JwtAuthenticationFilter(JwtUtil()).authenticate(credentials.credentials.strip(), session)


def getCurrentUser(currentUser=Depends(getOptionalCurrentUser)):
    if currentUser is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication is required")
    return currentUser


def requireRoles(*roles: str) -> Callable:
    normalizedRoles = {role.strip().upper() for role in roles}

    def dependency(currentUser=Depends(getCurrentUser)):
        role = (currentUser.role or "").strip().upper()
        if role not in normalizedRoles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access is denied")
        return currentUser

    return dependency

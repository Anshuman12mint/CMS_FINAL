from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class LoginRequest(BaseModel):
    loginId: str | None = None
    username: str | None = None
    password: str

    @model_validator(mode="after")
    def normalizeLegacyUsername(self) -> LoginRequest:
        if self.loginId is None and self.username is not None:
            self.loginId = self.username
        return self


class RegisterRequest(BaseModel):
    loginId: str | None = None
    username: str | None = None
    password: str = Field(min_length=8, max_length=100)
    email: EmailStr | None = None
    role: str
    studentId: int | None = None
    teacherId: int | None = None
    staffId: int | None = None
    accountStatus: str | None = None

    @model_validator(mode="after")
    def normalizeLegacyUsername(self) -> RegisterRequest:
        if self.loginId is None and self.username is not None:
            self.loginId = self.username
        return self


class RegisterCheckRequest(BaseModel):
    role: str
    loginId: str | None = None
    username: str | None = None
    dob: date

    @model_validator(mode="after")
    def normalizeLegacyUsername(self) -> RegisterCheckRequest:
        if self.loginId is None and self.username is not None:
            self.loginId = self.username
        return self


class RegistrationProfileSummary(BaseModel):
    profileType: str
    profileId: int
    code: str
    fullName: str | None = None
    maskedEmail: str | None = None
    courseCode: str | None = None
    department: str | None = None


class RegisterCheckResponse(BaseModel):
    eligible: bool = True
    registrationToken: str
    loginId: str
    role: str
    profileType: str
    profileId: int
    profileSummary: RegistrationProfileSummary


class RegisterCompleteRequest(BaseModel):
    registrationToken: str
    password: str = Field(min_length=8, max_length=100)


class RefreshRequest(BaseModel):
    refreshToken: str


class LogoutRequest(BaseModel):
    refreshToken: str


class AuthResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    token: str
    accessToken: str
    refreshToken: str
    tokenType: str = "Bearer"
    issuedAt: datetime
    expiresAt: datetime
    userId: int | None = None
    loginId: str | None = None
    username: str | None = None
    email: str | None = None
    role: str | None = None
    studentId: int | None = None
    teacherId: int | None = None
    staffId: int | None = None
    profileType: str | None = None
    profileId: int | None = None
    accountStatus: str | None = None
    dashboard: dict[str, Any] | None = None

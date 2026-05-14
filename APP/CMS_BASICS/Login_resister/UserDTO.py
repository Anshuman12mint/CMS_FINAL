from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    registeredAt: datetime | None = None
    lastLoginAt: datetime | None = None
    createdAt: datetime | None = None

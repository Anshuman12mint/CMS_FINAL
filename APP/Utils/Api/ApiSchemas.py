from __future__ import annotations

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    status: int
    code: str
    message: str
    requestId: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    version: str


class ReadinessResponse(HealthResponse):
    database: str


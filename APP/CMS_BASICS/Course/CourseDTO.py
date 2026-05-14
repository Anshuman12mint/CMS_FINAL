from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class CourseWriteRequest(BaseModel):
    courseCode: str | None = None
    courseName: str | None = None
    courseDescription: str | None = None


class CourseDTO(CourseWriteRequest):
    model_config = ConfigDict(from_attributes=True)

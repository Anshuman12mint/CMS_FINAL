from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from APP.Utils.Database.DatabaseConfig import Base


class User(Base):
    __tablename__ = "users"

    userId: Mapped[int] = mapped_column("user_id", Integer, primary_key=True, autoincrement=True)
    legacyUsername: Mapped[str | None] = mapped_column("username", String(50), unique=True, nullable=True)
    loginId: Mapped[str] = mapped_column("login_id", String(50), unique=True, nullable=False)
    passwordHash: Mapped[str] = mapped_column("password_hash", String(255), nullable=False)
    email: Mapped[str] = mapped_column("email", String(100), unique=True, nullable=False)
    role: Mapped[str] = mapped_column("role", String(20), nullable=False)
    accountStatus: Mapped[str] = mapped_column("account_status", String(20), nullable=False, default="ACTIVE")
    registeredAt: Mapped[datetime | None] = mapped_column("registered_at", DateTime(timezone=True), server_default=func.now())
    lastLoginAt: Mapped[datetime | None] = mapped_column("last_login_at", DateTime(timezone=True), nullable=True)
    createdAt: Mapped[datetime | None] = mapped_column("created_at", DateTime(timezone=True), server_default=func.now())
    studentId: Mapped[int | None] = mapped_column("student_id", ForeignKey("student.student_id"), unique=True, nullable=True)
    teacherId: Mapped[int | None] = mapped_column("teacher_id", ForeignKey("teacher.teacher_id"), unique=True, nullable=True)
    staffId: Mapped[int | None] = mapped_column("staff_id", ForeignKey("staff.staff_id"), unique=True, nullable=True)

    student = relationship("Student")
    teacher = relationship("Teacher")
    staff = relationship("Staff")

    @property
    def username(self) -> str:
        return self.loginId

    @username.setter
    def username(self, value: str) -> None:
        self.loginId = value
        self.legacyUsername = value

    @property
    def profileType(self) -> str | None:
        if self.studentId is not None:
            return "Student"
        if self.teacherId is not None:
            return "Teacher"
        if self.staffId is not None:
            return "Staff"
        return None

    @property
    def profileId(self) -> int | None:
        if self.studentId is not None:
            return self.studentId
        if self.teacherId is not None:
            return self.teacherId
        if self.staffId is not None:
            return self.staffId
        return None

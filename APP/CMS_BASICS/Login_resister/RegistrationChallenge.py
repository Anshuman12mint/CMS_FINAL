from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from APP.Utils.Database.DatabaseConfig import Base


class RegistrationChallenge(Base):
    __tablename__ = "registration_challenge"

    challengeId: Mapped[int] = mapped_column("challenge_id", Integer, primary_key=True, autoincrement=True)
    role: Mapped[str] = mapped_column("role", String(20), nullable=False)
    loginId: Mapped[str] = mapped_column("login_id", String(50), nullable=False, index=True)
    studentId: Mapped[int | None] = mapped_column("student_id", ForeignKey("student.student_id"), nullable=True)
    teacherId: Mapped[int | None] = mapped_column("teacher_id", ForeignKey("teacher.teacher_id"), nullable=True)
    staffId: Mapped[int | None] = mapped_column("staff_id", ForeignKey("staff.staff_id"), nullable=True)
    tokenHash: Mapped[str] = mapped_column("token_hash", String(128), unique=True, nullable=False)
    verifiedAt: Mapped[datetime | None] = mapped_column("verified_at", DateTime(timezone=True), server_default=func.now())
    expiresAt: Mapped[datetime] = mapped_column("expires_at", DateTime(timezone=True), nullable=False, index=True)
    consumedAt: Mapped[datetime | None] = mapped_column("consumed_at", DateTime(timezone=True), nullable=True)
    ipAddress: Mapped[str | None] = mapped_column("ip_address", String(64), nullable=True)
    userAgent: Mapped[str | None] = mapped_column("user_agent", String(255), nullable=True)
    createdAt: Mapped[datetime | None] = mapped_column("created_at", DateTime(timezone=True), server_default=func.now())

    student = relationship("Student")
    teacher = relationship("Teacher")
    staff = relationship("Staff")

from datetime import date as date_type

from sqlalchemy import Date, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from APP.Utils.Database.DatabaseConfig import Base


class Attendance(Base):
    __module__ = "APP.CMS_BASICS.Attendance.models"
    __tablename__ = "attendance"
    __table_args__ = (
        Index("ix_attendance_student_date", "student_id", "date"),
    )

    attendanceId: Mapped[int] = mapped_column("attendance_id", Integer, primary_key=True, autoincrement=True)
    studentId: Mapped[int] = mapped_column("student_id", ForeignKey("student.student_id"), nullable=False)
    date: Mapped[date_type] = mapped_column("date", Date, nullable=False)
    status: Mapped[str] = mapped_column("status", String(20), nullable=False)

    student = relationship("Student")

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from APP.Utils.Database.DatabaseConfig import Base


class Student(Base):
    __module__ = "APP.CMS_BASICS.Student.models"
    __tablename__ = "student"

    studentId: Mapped[int] = mapped_column("student_id", Integer, primary_key=True, autoincrement=True)
    studentCode: Mapped[str] = mapped_column("student_code", String(50), unique=True, nullable=False, index=True)
    firstName: Mapped[str] = mapped_column("first_name", String(50), nullable=False)
    lastName: Mapped[str] = mapped_column("last_name", String(50), nullable=False)
    dob: Mapped[date] = mapped_column("dob", Date, nullable=False)
    gender: Mapped[str] = mapped_column("gender", String(20), nullable=False)
    phoneNumber: Mapped[str] = mapped_column("phone_number", String(15), unique=True, nullable=False)
    email: Mapped[str] = mapped_column("email", String(100), unique=True, nullable=False)
    courseCode: Mapped[str] = mapped_column("course_code", String(10), ForeignKey("course.course_code"), nullable=False, index=True)
    admissionDate: Mapped[date] = mapped_column("admission_date", Date, nullable=False)
    address: Mapped[str | None] = mapped_column("address", Text, nullable=True)
    guardianName: Mapped[str | None] = mapped_column("guardian_name", String(100), nullable=True)
    guardianContact: Mapped[str | None] = mapped_column("guardian_contact", String(15), nullable=True)
    bloodGroup: Mapped[str | None] = mapped_column("blood_group", String(3), nullable=True)
    createdAt: Mapped[datetime | None] = mapped_column("created_at", DateTime(timezone=True), server_default=func.now())

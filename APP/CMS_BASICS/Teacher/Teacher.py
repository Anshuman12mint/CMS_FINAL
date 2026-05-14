from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from APP.Utils.Database.DatabaseConfig import Base


class Teacher(Base):
    __module__ = "APP.CMS_BASICS.Teacher.models"
    __tablename__ = "teacher"

    teacherId: Mapped[int] = mapped_column("teacher_id", Integer, primary_key=True, autoincrement=True)
    teacherCode: Mapped[str] = mapped_column("teacher_code", String(50), unique=True, nullable=False, index=True)
    firstName: Mapped[str] = mapped_column("first_name", String(50), nullable=False)
    lastName: Mapped[str] = mapped_column("last_name", String(50), nullable=False)
    dob: Mapped[date] = mapped_column("dob", Date, nullable=False)
    gender: Mapped[str] = mapped_column("gender", String(20), nullable=False)
    phoneNumber: Mapped[str] = mapped_column("phone_number", String(15), unique=True, nullable=False)
    email: Mapped[str] = mapped_column("email", String(100), unique=True, nullable=False)
    hireDate: Mapped[date] = mapped_column("hire_date", Date, nullable=False)
    department: Mapped[str | None] = mapped_column("department", String(100), nullable=True)
    address: Mapped[str | None] = mapped_column("address", Text, nullable=True)
    qualification: Mapped[str | None] = mapped_column("qualification", String(100), nullable=True)
    salary: Mapped[Decimal | None] = mapped_column("salary", Numeric(10, 2), nullable=True)
    createdAt: Mapped[datetime | None] = mapped_column("created_at", DateTime(timezone=True), server_default=func.now())

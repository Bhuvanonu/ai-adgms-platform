"""Academic domain ORM models: FacultyDetail, AcademicCalendar, Holiday, Subject, StudentRecord."""

from datetime import date
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONVariant, SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.document import GeneratedDocument, LessonPlan
    from app.models.file_extraction import ExtractedData, UploadedFile
    from app.models.user import User


class FacultyDetail(Base, TimestampMixin, SoftDeleteMixin):
    """Academic profile and designation metadata for faculty members."""

    __tablename__ = "faculty_details"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=True
    )
    employee_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    designation: Mapped[str] = mapped_column(String(100), nullable=False)
    department: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    qualification: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    specialization: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    experience_years: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    extra_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)

    # Relationships
    user: Mapped[Optional["User"]] = relationship("User", back_populates="faculty_profile")
    subjects: Mapped[List["Subject"]] = relationship("Subject", back_populates="faculty")
    lesson_plans: Mapped[List["LessonPlan"]] = relationship("LessonPlan", back_populates="faculty")

    def __repr__(self) -> str:
        return f"<FacultyDetail id={self.id} code={self.employee_code!r} name={self.name!r}>"


class AcademicCalendar(Base, TimestampMixin, SoftDeleteMixin):
    """Academic term calendar defining semester dates and working weekdays."""

    __tablename__ = "academic_calendars"
    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="ck_academic_calendar_dates"),
        Index("ix_academic_calendars_year_sem", "academic_year", "semester"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    semester: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    working_days: Mapped[List[str]] = mapped_column(
        JSONVariant,
        default=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        nullable=False,
    )
    total_working_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    source_file_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("uploaded_files.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    holidays: Mapped[List["Holiday"]] = relationship(
        "Holiday",
        back_populates="calendar",
        cascade="all, delete-orphan",
        order_by="Holiday.holiday_date.asc()",
    )
    lesson_plans: Mapped[List["LessonPlan"]] = relationship("LessonPlan", back_populates="calendar")
    source_file: Mapped[Optional["UploadedFile"]] = relationship(
        "UploadedFile", foreign_keys=[source_file_id]
    )

    def __repr__(self) -> str:
        return f"<AcademicCalendar id={self.id} year={self.academic_year!r} sem={self.semester!r}>"


class Holiday(Base, TimestampMixin):
    """Institutional holidays excluded from automated lesson plan scheduling."""

    __tablename__ = "holidays"
    __table_args__ = (
        UniqueConstraint("calendar_id", "holiday_date", name="uq_calendar_holiday_date"),
        CheckConstraint(
            "holiday_type IN ('public','institutional','exam','vacation')",
            name="ck_holiday_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    calendar_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("academic_calendars.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    holiday_type: Mapped[str] = mapped_column(
        String(50), default="institutional", server_default=text("'institutional'"), nullable=False
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    calendar: Mapped["AcademicCalendar"] = relationship("AcademicCalendar", back_populates="holidays")

    def __repr__(self) -> str:
        return f"<Holiday id={self.id} date={self.holiday_date} name={self.name!r}>"


class Subject(Base, TimestampMixin, SoftDeleteMixin):
    """Course/subject entity storing structured syllabus units and COs."""

    __tablename__ = "subjects"
    __table_args__ = (
        UniqueConstraint(
            "subject_code",
            "academic_year",
            "semester",
            "department",
            name="uq_subject_term_dept",
        ),
        CheckConstraint("credits >= 0", name="ck_subject_credits_non_negative"),
        CheckConstraint("total_hours >= 0", name="ck_subject_hours_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    subject_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    subject_name: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    semester: Mapped[str] = mapped_column(String(30), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    credits: Mapped[int] = mapped_column(Integer, default=3, server_default=text("3"), nullable=False)
    total_hours: Mapped[int] = mapped_column(Integer, default=45, server_default=text("45"), nullable=False)
    lecture_hours: Mapped[int] = mapped_column(Integer, default=3, server_default=text("3"), nullable=False)
    tutorial_hours: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    practical_hours: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    faculty_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("faculty_details.id", ondelete="SET NULL"), nullable=True, index=True
    )
    syllabus_data_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("extracted_data.id", ondelete="SET NULL"), nullable=True
    )
    course_outcomes: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSONVariant, nullable=True)
    modules: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSONVariant, nullable=True)
    textbooks: Mapped[Optional[List[str]]] = mapped_column(JSONVariant, nullable=True)

    # Relationships
    faculty: Mapped[Optional["FacultyDetail"]] = relationship("FacultyDetail", back_populates="subjects")
    syllabus_data: Mapped[Optional["ExtractedData"]] = relationship(
        "ExtractedData", back_populates="subjects"
    )
    lesson_plans: Mapped[List["LessonPlan"]] = relationship("LessonPlan", back_populates="subject")
    documents: Mapped[List["GeneratedDocument"]] = relationship(
        "GeneratedDocument", back_populates="subject"
    )
    student_records: Mapped[List["StudentRecord"]] = relationship(
        "StudentRecord", back_populates="subject"
    )

    def __repr__(self) -> str:
        return f"<Subject id={self.id} code={self.subject_code!r} name={self.subject_name!r}>"


class StudentRecord(Base, TimestampMixin, SoftDeleteMixin):
    """Student roster records imported from Excel/CSV files."""

    __tablename__ = "student_records"
    __table_args__ = (
        UniqueConstraint(
            "roll_number",
            "academic_year",
            "semester",
            "department",
            name="uq_student_roll_term_dept",
        ),
        Index("ix_student_records_dept_sem_year", "department", "semester", "academic_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roll_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    register_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    department: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    semester: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    batch: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    section: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_file_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("uploaded_files.id", ondelete="SET NULL"), nullable=True
    )
    attendance_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    extra_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)

    # Relationships
    subject: Mapped[Optional["Subject"]] = relationship("Subject", back_populates="student_records")
    source_file: Mapped[Optional["UploadedFile"]] = relationship(
        "UploadedFile", foreign_keys=[source_file_id]
    )

    def __repr__(self) -> str:
        return f"<StudentRecord id={self.id} roll={self.roll_number!r} name={self.full_name!r}>"

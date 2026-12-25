"""Extended relational models for the complete 19-section UBDTCE Course File platform."""

from datetime import date
from typing import Any, Dict, List, Optional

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


class Department(Base, TimestampMixin, SoftDeleteMixin):
    """Academic department metadata including Vision, Mission, PEOs, PSOs, and POs."""

    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    vision: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mission: Mapped[Optional[List[str]]] = mapped_column(JSONVariant, nullable=True)
    peos: Mapped[Optional[List[str]]] = mapped_column(JSONVariant, nullable=True)
    psos: Mapped[Optional[List[str]]] = mapped_column(JSONVariant, nullable=True)
    pos: Mapped[Optional[List[str]]] = mapped_column(JSONVariant, nullable=True)


class AcademicYear(Base, TimestampMixin):
    """Academic year configuration (e.g., 2025-26, 2026-27)."""

    __tablename__ = "academic_years"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    label: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)


class SemesterRecord(Base, TimestampMixin):
    """Semester definition (e.g., III Sem, Odd/Even)."""

    __tablename__ = "semesters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    term_type: Mapped[str] = mapped_column(String(10), nullable=False)  # ODD or EVEN


class CourseFile(Base, TimestampMixin, SoftDeleteMixin):
    """Master 'Enter Details Once' Course File record linking all 19 UBDTCE template sections."""

    __tablename__ = "course_files"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT','SUBMITTED','UNDER_REVIEW','CHANGES_REQUESTED','APPROVED','REJECTED')",
            name="ck_course_files_status",
        ),
        Index("ix_course_files_owner_status", "created_by", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    # Master Header Details (entered ONCE, applied to ALL 19 sections!)
    faculty_name: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    academic_year: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    batch: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    term_type: Mapped[str] = mapped_column(String(15), nullable=False, default="ODD")
    semester: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    section: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    subject_code: Mapped[str] = mapped_column(String(40), nullable=False, default="", index=True)
    sub_code: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    subject_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    short_name: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    course_type: Mapped[str] = mapped_column(String(30), nullable=False, default="PCC")
    department: Mapped[str] = mapped_column(
        String(150), nullable=False, default="DEPARTMENT OF MASTER OF COMPUTER APPLICATIONS"
    )
    ltp: Mapped[str] = mapped_column(String(30), nullable=False, default="3:0:0")
    credits: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    total_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    cie_marks_max: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    see_marks_max: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    exam_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    sem_start_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    sem_end_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    test1_schedule: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    test2_schedule: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    # Links to existing domain entities
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    calendar_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("academic_calendars.id", ondelete="SET NULL"), nullable=True
    )
    template_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("templates.id", ondelete="SET NULL"), nullable=True
    )
    template_version_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("template_versions.id", ondelete="SET NULL"), nullable=True
    )
    document_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("generated_documents.id", ondelete="SET NULL"), nullable=True
    )
    syllabus_file_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("uploaded_files.id", ondelete="SET NULL"), nullable=True
    )
    student_list_file_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("uploaded_files.id", ondelete="SET NULL"), nullable=True
    )

    # Complete structured payload covering all 19 sections (JSON for flexible editing)
    # Keys: syllabus, materials, timetable, lesson_plan, students, ia1_paper, ia1_scheme,
    # ia2_paper, ia2_scheme, cie_marks, weak_bright_settings, assignment1, assignment2,
    # cocurricular, attendance, result_analysis, copo, attachments, supporting_records
    sections_data: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)

    # Workflow
    status: Mapped[str] = mapped_column(
        String(40), default="DRAFT", server_default=text("'DRAFT'"), nullable=False, index=True
    )
    validation_status: Mapped[str] = mapped_column(
        String(30), default="pending", server_default=text("'pending'"), nullable=False
    )
    current_version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Normalized child relationships
    course_outcomes: Mapped[List["CourseOutcome"]] = relationship(
        "CourseOutcome", back_populates="course_file", cascade="all, delete-orphan"
    )
    syllabus_modules: Mapped[List["SyllabusModule"]] = relationship(
        "SyllabusModule", back_populates="course_file", cascade="all, delete-orphan"
    )
    co_po_mappings: Mapped[List["CoPoMapping"]] = relationship(
        "CoPoMapping", back_populates="course_file", cascade="all, delete-orphan"
    )
    cie_assessments: Mapped[List["CieAssessment"]] = relationship(
        "CieAssessment", back_populates="course_file", cascade="all, delete-orphan"
    )
    cie_marks: Mapped[List["CieMark"]] = relationship(
        "CieMark", back_populates="course_file", cascade="all, delete-orphan"
    )
    attendance_records: Mapped[List["AttendanceRecord"]] = relationship(
        "AttendanceRecord", back_populates="course_file", cascade="all, delete-orphan"
    )
    timetable_entries: Mapped[List["TimetableEntry"]] = relationship(
        "TimetableEntry", back_populates="course_file", cascade="all, delete-orphan"
    )
    feedback_records: Mapped[List["FeedbackRecord"]] = relationship(
        "FeedbackRecord", back_populates="course_file", cascade="all, delete-orphan"
    )


class CourseOutcome(Base, TimestampMixin):
    __tablename__ = "course_outcomes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    blooms_level: Mapped[str] = mapped_column(String(20), nullable=False, default="L2")
    course_file: Mapped["CourseFile"] = relationship("CourseFile", back_populates="course_outcomes")


class SyllabusModule(Base, TimestampMixin):
    __tablename__ = "syllabus_modules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module_number: Mapped[int] = mapped_column(Integer, nullable=False)
    module_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hours: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    raw_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    course_file: Mapped["CourseFile"] = relationship("CourseFile", back_populates="syllabus_modules")
    topics: Mapped[List["SyllabusTopic"]] = relationship(
        "SyllabusTopic", back_populates="module", cascade="all, delete-orphan"
    )


class SyllabusTopic(Base, TimestampMixin):
    __tablename__ = "syllabus_topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    module_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("syllabus_modules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    hours: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    module: Mapped["SyllabusModule"] = relationship("SyllabusModule", back_populates="topics")


class TimetableEntry(Base, TimestampMixin):
    __tablename__ = "timetable_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scope: Mapped[str] = mapped_column(String(20), nullable=False, default="faculty")  # class | faculty
    day_of_week: Mapped[str] = mapped_column(String(15), nullable=False)
    slot_label: Mapped[str] = mapped_column(String(40), nullable=False)
    section: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    subject_label: Mapped[str] = mapped_column(String(120), nullable=False)
    course_file: Mapped["CourseFile"] = relationship("CourseFile", back_populates="timetable_entries")


class CieAssessment(Base, TimestampMixin):
    __tablename__ = "cie_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assessment_type: Mapped[str] = mapped_column(String(30), nullable=False)  # IA1 | IA2 | ASSIGN1 | ASSIGN2 | QUIZ
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    assessment_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    max_marks: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    questions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSONVariant, default=list, nullable=False)
    scheme_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSONVariant, default=list, nullable=False)
    course_file: Mapped["CourseFile"] = relationship("CourseFile", back_populates="cie_assessments")


class CieMark(Base, TimestampMixin):
    __tablename__ = "cie_marks"
    __table_args__ = (
        UniqueConstraint("course_file_id", "usn", name="uq_cie_mark_course_usn"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    usn: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    student_name: Mapped[str] = mapped_column(String(150), nullable=False)
    ia1: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ia2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ia_avg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    assignment: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    project_work: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_cia: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # bright | weak | regular | absent
    course_file: Mapped["CourseFile"] = relationship("CourseFile", back_populates="cie_marks")


class AttendanceRecord(Base, TimestampMixin):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("course_file_id", "usn", name="uq_attendance_course_usn"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    usn: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    student_name: Mapped[str] = mapped_column(String(150), nullable=False)
    classes_conducted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    classes_attended: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    percentage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    course_file: Mapped["CourseFile"] = relationship("CourseFile", back_populates="attendance_records")


class CoPoMapping(Base, TimestampMixin):
    __tablename__ = "co_po_mappings"
    __table_args__ = (
        UniqueConstraint("course_file_id", "co_code", "po_code", name="uq_copo_course_co_po"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    co_code: Mapped[str] = mapped_column(String(20), nullable=False)
    po_code: Mapped[str] = mapped_column(String(20), nullable=False)
    level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    justification: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    course_file: Mapped["CourseFile"] = relationship("CourseFile", back_populates="co_po_mappings")


class FeedbackRecord(Base, TimestampMixin):
    __tablename__ = "feedback_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feedback_type: Mapped[str] = mapped_column(String(40), default="student_feedback", nullable=False)
    average_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_score: Mapped[Optional[float]] = mapped_column(Float, default=25.0, nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_file_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("uploaded_files.id", ondelete="SET NULL"), nullable=True
    )
    course_file: Mapped["CourseFile"] = relationship("CourseFile", back_populates="feedback_records")


class AuditLog(Base, TimestampMixin):
    """Immutable system-wide audit trail."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    actor_role: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)

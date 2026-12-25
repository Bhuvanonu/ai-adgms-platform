"""LessonPlan, GeneratedDocument, and DocumentVersion ORM models."""

from datetime import date, datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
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
    from app.models.academic import AcademicCalendar, FacultyDetail, Subject
    from app.models.template import Template, TemplateVersion
    from app.models.user import User
    from app.models.workflow import ApprovalLog, ReviewerComment


class LessonPlan(Base, TimestampMixin, SoftDeleteMixin):
    """Automated lesson schedule mapping syllabus topics onto academic calendar dates."""

    __tablename__ = "lesson_plans"
    __table_args__ = (
        CheckConstraint("total_planned_hours >= 0", name="ck_lesson_plan_hours_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    subject_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    faculty_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("faculty_details.id", ondelete="SET NULL"), nullable=True, index=True
    )
    calendar_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("academic_calendars.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    weekly_schedule: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    total_planned_hours: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    schedule_entries: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONVariant, default=list, nullable=False
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    subject: Mapped["Subject"] = relationship("Subject", back_populates="lesson_plans")
    faculty: Mapped[Optional["FacultyDetail"]] = relationship(
        "FacultyDetail", back_populates="lesson_plans"
    )
    calendar: Mapped[Optional["AcademicCalendar"]] = relationship(
        "AcademicCalendar", back_populates="lesson_plans"
    )
    documents: Mapped[List["GeneratedDocument"]] = relationship(
        "GeneratedDocument", back_populates="lesson_plan"
    )

    def __repr__(self) -> str:
        return f"<LessonPlan id={self.id} title={self.title!r}>"


class GeneratedDocument(Base, TimestampMixin, SoftDeleteMixin):
    """Generated institutional document with workflow status and template version pinning."""

    __tablename__ = "generated_documents"
    __table_args__ = (
        CheckConstraint(
            "document_type IN ('lesson_plan','work_diary','teaching_plan','co_po_matrix','course_file','academic_report')",
            name="ck_generated_documents_type",
        ),
        CheckConstraint(
            "status IN ('DRAFT','SUBMITTED','UNDER_REVIEW','CHANGES_REQUESTED','APPROVED','REJECTED')",
            name="ck_generated_documents_status",
        ),
        CheckConstraint(
            "validation_status IN ('pending','valid','warnings','invalid')",
            name="ck_generated_documents_validation_status",
        ),
        Index("ix_generated_documents_creator_status", "created_by", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    document_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    template_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("templates.id", ondelete="SET NULL"), nullable=True
    )
    template_version_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("template_versions.id", ondelete="RESTRICT"), nullable=True
    )
    lesson_plan_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("lesson_plans.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_reviewer_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(40), default="DRAFT", server_default=text("'DRAFT'"), nullable=False, index=True
    )
    current_version_number: Mapped[int] = mapped_column(
        Integer, default=1, server_default=text("1"), nullable=False
    )
    content_json: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    rendered_html: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    validation_status: Mapped[str] = mapped_column(
        String(30), default="pending", server_default=text("'pending'"), nullable=False
    )
    validation_report: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    is_locked: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    subject: Mapped[Optional["Subject"]] = relationship("Subject", back_populates="documents")
    template: Mapped[Optional["Template"]] = relationship("Template", foreign_keys=[template_id])
    template_version: Mapped[Optional["TemplateVersion"]] = relationship(
        "TemplateVersion", back_populates="generated_documents", foreign_keys=[template_version_id]
    )
    lesson_plan: Mapped[Optional["LessonPlan"]] = relationship(
        "LessonPlan", back_populates="documents", foreign_keys=[lesson_plan_id]
    )
    creator: Mapped[Optional["User"]] = relationship(
        "User", back_populates="created_documents", foreign_keys=[created_by]
    )
    reviewer: Mapped[Optional["User"]] = relationship(
        "User", back_populates="assigned_reviews", foreign_keys=[assigned_reviewer_id]
    )
    approver: Mapped[Optional["User"]] = relationship("User", foreign_keys=[approved_by])
    versions: Mapped[List["DocumentVersion"]] = relationship(
        "DocumentVersion",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentVersion.version_number.desc()",
    )
    approval_logs: Mapped[List["ApprovalLog"]] = relationship(
        "ApprovalLog",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="ApprovalLog.created_at.desc()",
    )
    comments: Mapped[List["ReviewerComment"]] = relationship(
        "ReviewerComment",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="ReviewerComment.created_at.desc()",
    )

    def __repr__(self) -> str:
        return f"<GeneratedDocument id={self.id} title={self.title!r} status={self.status!r}>"


class DocumentVersion(Base, TimestampMixin):
    """Immutable revision snapshot for document version control and auditability."""

    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="uq_document_version_num"),
        CheckConstraint("version_number >= 1", name="ck_document_version_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("generated_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    content_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    rendered_html: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_snapshot: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    status_at_version: Mapped[str] = mapped_column(String(40), nullable=False)
    change_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    edited_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    pdf_file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    docx_file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Relationships
    document: Mapped["GeneratedDocument"] = relationship(
        "GeneratedDocument", back_populates="versions"
    )
    editor: Mapped[Optional["User"]] = relationship("User", foreign_keys=[edited_by])

    def __repr__(self) -> str:
        return f"<DocumentVersion id={self.id} doc_id={self.document_id} v={self.version_number}>"

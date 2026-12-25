"""Workflow ORM models: ApprovalLog and ReviewerComment."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.document import GeneratedDocument
    from app.models.user import User


class ApprovalLog(Base, TimestampMixin):
    """Immutable audit trail for document workflow state transitions."""

    __tablename__ = "approval_logs"
    __table_args__ = (
        CheckConstraint(
            "action IN ('SUBMIT','START_REVIEW','REQUEST_CHANGES','RESUBMIT','APPROVE','REJECT','CREATE_REVISION')",
            name="ck_approval_log_action",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("generated_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    from_status: Mapped[str] = mapped_column(String(40), nullable=False)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    document: Mapped["GeneratedDocument"] = relationship(
        "GeneratedDocument", back_populates="approval_logs"
    )
    actor: Mapped[Optional["User"]] = relationship(
        "User", back_populates="approval_logs", foreign_keys=[actor_id]
    )

    def __repr__(self) -> str:
        return f"<ApprovalLog id={self.id} doc={self.document_id} action={self.action!r}>"


class ReviewerComment(Base, TimestampMixin, SoftDeleteMixin):
    """Inline comments, remarks, and change requests from HOD/Reviewers."""

    __tablename__ = "reviewer_comments"
    __table_args__ = (
        CheckConstraint(
            "comment_type IN ('remark','inline','change_request','rejection_reason')",
            name="ck_reviewer_comment_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("generated_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    author_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    section_key: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    comment_text: Mapped[str] = mapped_column(Text, nullable=False)
    comment_type: Mapped[str] = mapped_column(
        String(40), default="remark", server_default=text("'remark'"), nullable=False
    )
    is_resolved: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    resolved_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    document: Mapped["GeneratedDocument"] = relationship(
        "GeneratedDocument", back_populates="comments"
    )
    author: Mapped[Optional["User"]] = relationship(
        "User", back_populates="comments", foreign_keys=[author_id]
    )
    resolver: Mapped[Optional["User"]] = relationship("User", foreign_keys=[resolved_by])

    def __repr__(self) -> str:
        return f"<ReviewerComment id={self.id} doc={self.document_id} resolved={self.is_resolved}>"

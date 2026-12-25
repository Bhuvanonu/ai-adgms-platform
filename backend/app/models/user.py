"""User and Role ORM models."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONVariant, SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.academic import FacultyDetail
    from app.models.document import GeneratedDocument
    from app.models.file_extraction import UploadedFile
    from app.models.workflow import ApprovalLog, ReviewerComment


class Role(Base, TimestampMixin):
    """RBAC Role definitions (admin, faculty, hod)."""

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    permissions: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)

    users: Mapped[List["User"]] = relationship("User", back_populates="role")

    def __repr__(self) -> str:
        return f"<Role id={self.id} name={self.name!r}>"


class User(Base, TimestampMixin, SoftDeleteMixin):
    """System user account (never stores plaintext passwords)."""

    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_role_active", "role_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("roles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    employee_id: Mapped[Optional[str]] = mapped_column(String(50), unique=True, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    role: Mapped["Role"] = relationship("Role", back_populates="users")
    faculty_profile: Mapped[Optional["FacultyDetail"]] = relationship(
        "FacultyDetail", back_populates="user", uselist=False
    )
    uploaded_files: Mapped[List["UploadedFile"]] = relationship(
        "UploadedFile", back_populates="uploader", foreign_keys="UploadedFile.uploaded_by"
    )
    created_documents: Mapped[List["GeneratedDocument"]] = relationship(
        "GeneratedDocument",
        back_populates="creator",
        foreign_keys="GeneratedDocument.created_by",
    )
    assigned_reviews: Mapped[List["GeneratedDocument"]] = relationship(
        "GeneratedDocument",
        back_populates="reviewer",
        foreign_keys="GeneratedDocument.assigned_reviewer_id",
    )
    approval_logs: Mapped[List["ApprovalLog"]] = relationship(
        "ApprovalLog", back_populates="actor", foreign_keys="ApprovalLog.actor_id"
    )
    comments: Mapped[List["ReviewerComment"]] = relationship(
        "ReviewerComment", back_populates="author", foreign_keys="ReviewerComment.author_id"
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r} role_id={self.role_id}>"

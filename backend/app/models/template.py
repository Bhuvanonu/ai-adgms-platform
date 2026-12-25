"""Template and TemplateVersion ORM models."""

from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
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
    from app.models.document import GeneratedDocument
    from app.models.user import User


class Template(Base, TimestampMixin, SoftDeleteMixin):
    """Master institutional document template definition."""

    __tablename__ = "templates"
    __table_args__ = (
        CheckConstraint(
            "document_type IN ('lesson_plan','work_diary','teaching_plan','co_po_matrix','course_file','academic_report')",
            name="ck_templates_document_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    document_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    current_version_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey(
            "template_versions.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_templates_current_version_id",
        ),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    versions: Mapped[List["TemplateVersion"]] = relationship(
        "TemplateVersion",
        back_populates="template",
        foreign_keys="TemplateVersion.template_id",
        cascade="all, delete-orphan",
        order_by="TemplateVersion.version_number.desc()",
    )
    current_version: Mapped[Optional["TemplateVersion"]] = relationship(
        "TemplateVersion",
        foreign_keys=[current_version_id],
        post_update=True,
    )
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])

    def __repr__(self) -> str:
        return f"<Template id={self.id} code={self.code!r} type={self.document_type!r}>"


class TemplateVersion(Base, TimestampMixin):
    """Immutable version snapshot of a template so old documents keep original layouts."""

    __tablename__ = "template_versions"
    __table_args__ = (
        UniqueConstraint("template_id", "version_number", name="uq_template_version_num"),
        CheckConstraint("version_number >= 1", name="ck_template_version_positive"),
        CheckConstraint(
            "template_format IN ('docx','json','html')",
            name="ck_template_version_format",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    template_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    template_format: Mapped[str] = mapped_column(String(20), nullable=False)
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    structure_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    placeholders: Mapped[List[str]] = mapped_column(JSONVariant, default=list, nullable=False)
    header_config: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    footer_config: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    changelog: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    template: Mapped["Template"] = relationship(
        "Template", back_populates="versions", foreign_keys=[template_id]
    )
    generated_documents: Mapped[List["GeneratedDocument"]] = relationship(
        "GeneratedDocument", back_populates="template_version"
    )

    def __repr__(self) -> str:
        return f"<TemplateVersion id={self.id} template_id={self.template_id} v={self.version_number}>"

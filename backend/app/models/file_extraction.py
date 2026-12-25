"""UploadedFile and ExtractedData ORM models."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONVariant, SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.academic import Subject
    from app.models.user import User


class UploadedFile(Base, TimestampMixin, SoftDeleteMixin):
    """Tracks multi-format files uploaded by users with integrity metadata."""

    __tablename__ = "uploaded_files"
    __table_args__ = (
        CheckConstraint("file_size >= 0", name="ck_uploaded_files_size_non_negative"),
        CheckConstraint(
            "processing_status IN ('uploaded','processing','processed','failed')",
            name="ck_uploaded_files_status",
        ),
        Index("ix_uploaded_files_category_status", "category", "processing_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    detected_mime_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    file_extension: Mapped[str] = mapped_column(String(20), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    processing_status: Mapped[str] = mapped_column(
        String(40), default="uploaded", server_default=text("'uploaded'"), nullable=False, index=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Relationships
    uploader: Mapped[Optional["User"]] = relationship(
        "User", back_populates="uploaded_files", foreign_keys=[uploaded_by]
    )
    extracted_items: Mapped[List["ExtractedData"]] = relationship(
        "ExtractedData", back_populates="uploaded_file", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<UploadedFile id={self.id} filename={self.original_filename!r} status={self.processing_status!r}>"


class ExtractedData(Base, TimestampMixin, SoftDeleteMixin):
    """Stores raw and NLP-structured output from PDF/OCR/Excel extraction."""

    __tablename__ = "extracted_data"
    __table_args__ = (
        CheckConstraint(
            "extraction_type IN ('syllabus','students','faculty','calendar','holidays')",
            name="ck_extracted_data_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    file_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("uploaded_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    extraction_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    extraction_method: Mapped[str] = mapped_column(String(50), nullable=False)
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    structured_json: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    corrected_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    validation_warnings: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSONVariant, nullable=True)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    verified_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    uploaded_file: Mapped["UploadedFile"] = relationship(
        "UploadedFile", back_populates="extracted_items"
    )
    verifier: Mapped[Optional["User"]] = relationship("User", foreign_keys=[verified_by])
    subjects: Mapped[List["Subject"]] = relationship("Subject", back_populates="syllabus_data")

    def __repr__(self) -> str:
        return f"<ExtractedData id={self.id} type={self.extraction_type!r} verified={self.is_verified}>"

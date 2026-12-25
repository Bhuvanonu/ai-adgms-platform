"""Initial database schema for AI-ADGMS (17 tables).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-08 00:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    # 1. roles
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("permissions", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_roles_id", "roles", ["id"], unique=False)
    op.create_index("ix_roles_name", "roles", ["name"], unique=True)

    # 2. users
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("username", sa.String(length=100), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=True),
        sa.Column("employee_id", sa.String(length=50), nullable=True),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("employee_id"),
    )
    op.create_index("ix_users_id", "users", ["id"], unique=False)
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_index("ix_users_role_id", "users", ["role_id"], unique=False)
    op.create_index("ix_users_department", "users", ["department"], unique=False)
    op.create_index("ix_users_is_deleted", "users", ["is_deleted"], unique=False)
    op.create_index("ix_users_role_active", "users", ["role_id", "is_active"], unique=False)

    # 3. templates (current_version_id FK added after template_versions is created)
    op.create_table(
        "templates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("document_type", sa.String(length=60), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("department", sa.String(length=120), nullable=True),
        sa.Column("current_version_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "document_type IN ('lesson_plan','work_diary','teaching_plan','co_po_matrix','course_file','academic_report')",
            name="ck_templates_document_type",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_templates_id", "templates", ["id"], unique=False)
    op.create_index("ix_templates_name", "templates", ["name"], unique=False)
    op.create_index("ix_templates_code", "templates", ["code"], unique=True)
    op.create_index("ix_templates_document_type", "templates", ["document_type"], unique=False)
    op.create_index("ix_templates_department", "templates", ["department"], unique=False)
    op.create_index("ix_templates_is_deleted", "templates", ["is_deleted"], unique=False)

    # 4. template_versions
    op.create_table(
        "template_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("template_format", sa.String(length=20), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=True),
        sa.Column("structure_json", JSON_TYPE, nullable=True),
        sa.Column("placeholders", JSON_TYPE, nullable=False),
        sa.Column("header_config", JSON_TYPE, nullable=True),
        sa.Column("footer_config", JSON_TYPE, nullable=True),
        sa.Column("changelog", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("version_number >= 1", name="ck_template_version_positive"),
        sa.CheckConstraint("template_format IN ('docx','json','html')", name="ck_template_version_format"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_id"], ["templates.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_id", "version_number", name="uq_template_version_num"),
    )
    op.create_index("ix_template_versions_id", "template_versions", ["id"], unique=False)
    op.create_index("ix_template_versions_template_id", "template_versions", ["template_id"], unique=False)

    if op.get_bind().dialect.name != "sqlite":
        op.create_foreign_key(
            "fk_templates_current_version_id",
            "templates",
            "template_versions",
            ["current_version_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # 5. uploaded_files
    op.create_table(
        "uploaded_files",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("detected_mime_type", sa.String(length=120), nullable=True),
        sa.Column("file_extension", sa.String(length=20), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("processing_status", sa.String(length=40), server_default=sa.text("'uploaded'"), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("uploaded_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("file_size >= 0", name="ck_uploaded_files_size_non_negative"),
        sa.CheckConstraint(
            "processing_status IN ('uploaded','processing','processed','failed')",
            name="ck_uploaded_files_status",
        ),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_filename"),
    )
    op.create_index("ix_uploaded_files_id", "uploaded_files", ["id"], unique=False)
    op.create_index("ix_uploaded_files_checksum_sha256", "uploaded_files", ["checksum_sha256"], unique=False)
    op.create_index("ix_uploaded_files_category", "uploaded_files", ["category"], unique=False)
    op.create_index("ix_uploaded_files_processing_status", "uploaded_files", ["processing_status"], unique=False)
    op.create_index("ix_uploaded_files_uploaded_by", "uploaded_files", ["uploaded_by"], unique=False)
    op.create_index("ix_uploaded_files_is_deleted", "uploaded_files", ["is_deleted"], unique=False)
    op.create_index("ix_uploaded_files_category_status", "uploaded_files", ["category", "processing_status"], unique=False)

    # 6. extracted_data
    op.create_table(
        "extracted_data",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("file_id", sa.Integer(), nullable=False),
        sa.Column("extraction_type", sa.String(length=50), nullable=False),
        sa.Column("extraction_method", sa.String(length=50), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("structured_json", JSON_TYPE, nullable=False),
        sa.Column("corrected_json", JSON_TYPE, nullable=True),
        sa.Column("validation_warnings", JSON_TYPE, nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("is_verified", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("verified_by", sa.Integer(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "extraction_type IN ('syllabus','students','faculty','calendar','holidays')",
            name="ck_extracted_data_type",
        ),
        sa.ForeignKeyConstraint(["file_id"], ["uploaded_files.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["verified_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_extracted_data_id", "extracted_data", ["id"], unique=False)
    op.create_index("ix_extracted_data_file_id", "extracted_data", ["file_id"], unique=False)
    op.create_index("ix_extracted_data_extraction_type", "extracted_data", ["extraction_type"], unique=False)
    op.create_index("ix_extracted_data_is_deleted", "extracted_data", ["is_deleted"], unique=False)

    # 7. faculty_details
    op.create_table(
        "faculty_details",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("employee_code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("designation", sa.String(length=100), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=False),
        sa.Column("qualification", sa.String(length=200), nullable=True),
        sa.Column("specialization", sa.String(length=255), nullable=True),
        sa.Column("experience_years", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("extra_metadata", JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_faculty_details_id", "faculty_details", ["id"], unique=False)
    op.create_index("ix_faculty_details_employee_code", "faculty_details", ["employee_code"], unique=True)
    op.create_index("ix_faculty_details_email", "faculty_details", ["email"], unique=False)
    op.create_index("ix_faculty_details_department", "faculty_details", ["department"], unique=False)
    op.create_index("ix_faculty_details_is_deleted", "faculty_details", ["is_deleted"], unique=False)

    # 8. academic_calendars
    op.create_table(
        "academic_calendars",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("semester", sa.String(length=30), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("working_days", JSON_TYPE, nullable=False),
        sa.Column("total_working_days", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("source_file_id", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("end_date >= start_date", name="ck_academic_calendar_dates"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_file_id"], ["uploaded_files.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_academic_calendars_id", "academic_calendars", ["id"], unique=False)
    op.create_index("ix_academic_calendars_academic_year", "academic_calendars", ["academic_year"], unique=False)
    op.create_index("ix_academic_calendars_semester", "academic_calendars", ["semester"], unique=False)
    op.create_index("ix_academic_calendars_department", "academic_calendars", ["department"], unique=False)
    op.create_index("ix_academic_calendars_is_deleted", "academic_calendars", ["is_deleted"], unique=False)
    op.create_index("ix_academic_calendars_year_sem", "academic_calendars", ["academic_year", "semester"], unique=False)

    # 9. holidays
    op.create_table(
        "holidays",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("calendar_id", sa.Integer(), nullable=False),
        sa.Column("holiday_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("holiday_type", sa.String(length=50), server_default=sa.text("'institutional'"), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("holiday_type IN ('public','institutional','exam','vacation')", name="ck_holiday_type"),
        sa.ForeignKeyConstraint(["calendar_id"], ["academic_calendars.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("calendar_id", "holiday_date", name="uq_calendar_holiday_date"),
    )
    op.create_index("ix_holidays_id", "holidays", ["id"], unique=False)
    op.create_index("ix_holidays_calendar_id", "holidays", ["calendar_id"], unique=False)
    op.create_index("ix_holidays_holiday_date", "holidays", ["holiday_date"], unique=False)

    # 10. subjects
    op.create_table(
        "subjects",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("subject_code", sa.String(length=30), nullable=False),
        sa.Column("subject_name", sa.String(length=255), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=False),
        sa.Column("semester", sa.String(length=30), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("credits", sa.Integer(), server_default=sa.text("3"), nullable=False),
        sa.Column("total_hours", sa.Integer(), server_default=sa.text("45"), nullable=False),
        sa.Column("lecture_hours", sa.Integer(), server_default=sa.text("3"), nullable=False),
        sa.Column("tutorial_hours", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("practical_hours", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("faculty_id", sa.Integer(), nullable=True),
        sa.Column("syllabus_data_id", sa.Integer(), nullable=True),
        sa.Column("course_outcomes", JSON_TYPE, nullable=True),
        sa.Column("modules", JSON_TYPE, nullable=True),
        sa.Column("textbooks", JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("credits >= 0", name="ck_subject_credits_non_negative"),
        sa.CheckConstraint("total_hours >= 0", name="ck_subject_hours_non_negative"),
        sa.ForeignKeyConstraint(["faculty_id"], ["faculty_details.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["syllabus_data_id"], ["extracted_data.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("subject_code", "academic_year", "semester", "department", name="uq_subject_term_dept"),
    )
    op.create_index("ix_subjects_id", "subjects", ["id"], unique=False)
    op.create_index("ix_subjects_subject_code", "subjects", ["subject_code"], unique=False)
    op.create_index("ix_subjects_department", "subjects", ["department"], unique=False)
    op.create_index("ix_subjects_faculty_id", "subjects", ["faculty_id"], unique=False)
    op.create_index("ix_subjects_is_deleted", "subjects", ["is_deleted"], unique=False)

    # 11. student_records
    op.create_table(
        "student_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("roll_number", sa.String(length=50), nullable=False),
        sa.Column("register_number", sa.String(length=50), nullable=True),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("department", sa.String(length=120), nullable=False),
        sa.Column("semester", sa.String(length=30), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("batch", sa.String(length=30), nullable=True),
        sa.Column("section", sa.String(length=20), nullable=True),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("source_file_id", sa.Integer(), nullable=True),
        sa.Column("attendance_percentage", sa.Float(), nullable=True),
        sa.Column("extra_data", JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["source_file_id"], ["uploaded_files.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("roll_number", "academic_year", "semester", "department", name="uq_student_roll_term_dept"),
    )
    op.create_index("ix_student_records_id", "student_records", ["id"], unique=False)
    op.create_index("ix_student_records_roll_number", "student_records", ["roll_number"], unique=False)
    op.create_index("ix_student_records_register_number", "student_records", ["register_number"], unique=False)
    op.create_index("ix_student_records_department", "student_records", ["department"], unique=False)
    op.create_index("ix_student_records_semester", "student_records", ["semester"], unique=False)
    op.create_index("ix_student_records_academic_year", "student_records", ["academic_year"], unique=False)
    op.create_index("ix_student_records_subject_id", "student_records", ["subject_id"], unique=False)
    op.create_index("ix_student_records_is_deleted", "student_records", ["is_deleted"], unique=False)
    op.create_index(
        "ix_student_records_dept_sem_year",
        "student_records",
        ["department", "semester", "academic_year"],
        unique=False,
    )

    # 12. lesson_plans
    op.create_table(
        "lesson_plans",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=False),
        sa.Column("faculty_id", sa.Integer(), nullable=True),
        sa.Column("calendar_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("weekly_schedule", JSON_TYPE, nullable=False),
        sa.Column("total_planned_hours", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("schedule_entries", JSON_TYPE, nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("total_planned_hours >= 0", name="ck_lesson_plan_hours_non_negative"),
        sa.ForeignKeyConstraint(["calendar_id"], ["academic_calendars.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["faculty_id"], ["faculty_details.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lesson_plans_id", "lesson_plans", ["id"], unique=False)
    op.create_index("ix_lesson_plans_subject_id", "lesson_plans", ["subject_id"], unique=False)
    op.create_index("ix_lesson_plans_faculty_id", "lesson_plans", ["faculty_id"], unique=False)
    op.create_index("ix_lesson_plans_calendar_id", "lesson_plans", ["calendar_id"], unique=False)
    op.create_index("ix_lesson_plans_is_deleted", "lesson_plans", ["is_deleted"], unique=False)

    # 13. generated_documents
    op.create_table(
        "generated_documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("document_type", sa.String(length=60), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("template_id", sa.Integer(), nullable=True),
        sa.Column("template_version_id", sa.Integer(), nullable=True),
        sa.Column("lesson_plan_id", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("assigned_reviewer_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=40), server_default=sa.text("'DRAFT'"), nullable=False),
        sa.Column("current_version_number", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("content_json", JSON_TYPE, nullable=False),
        sa.Column("rendered_html", sa.Text(), nullable=True),
        sa.Column("validation_status", sa.String(length=30), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("validation_report", JSON_TYPE, nullable=True),
        sa.Column("is_locked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "document_type IN ('lesson_plan','work_diary','teaching_plan','co_po_matrix','course_file','academic_report')",
            name="ck_generated_documents_type",
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT','SUBMITTED','UNDER_REVIEW','CHANGES_REQUESTED','APPROVED','REJECTED')",
            name="ck_generated_documents_status",
        ),
        sa.CheckConstraint(
            "validation_status IN ('pending','valid','warnings','invalid')",
            name="ck_generated_documents_validation_status",
        ),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_reviewer_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lesson_plan_id"], ["lesson_plans.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_id"], ["templates.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_version_id"], ["template_versions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_generated_documents_id", "generated_documents", ["id"], unique=False)
    op.create_index("ix_generated_documents_title", "generated_documents", ["title"], unique=False)
    op.create_index("ix_generated_documents_document_type", "generated_documents", ["document_type"], unique=False)
    op.create_index("ix_generated_documents_subject_id", "generated_documents", ["subject_id"], unique=False)
    op.create_index("ix_generated_documents_created_by", "generated_documents", ["created_by"], unique=False)
    op.create_index(
        "ix_generated_documents_assigned_reviewer_id",
        "generated_documents",
        ["assigned_reviewer_id"],
        unique=False,
    )
    op.create_index("ix_generated_documents_status", "generated_documents", ["status"], unique=False)
    op.create_index("ix_generated_documents_is_deleted", "generated_documents", ["is_deleted"], unique=False)
    op.create_index(
        "ix_generated_documents_creator_status",
        "generated_documents",
        ["created_by", "status"],
        unique=False,
    )

    # 14. document_versions
    op.create_table(
        "document_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("content_snapshot", JSON_TYPE, nullable=False),
        sa.Column("rendered_html", sa.Text(), nullable=True),
        sa.Column("metadata_snapshot", JSON_TYPE, nullable=True),
        sa.Column("status_at_version", sa.String(length=40), nullable=False),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("edited_by", sa.Integer(), nullable=True),
        sa.Column("pdf_file_path", sa.String(length=500), nullable=True),
        sa.Column("docx_file_path", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("version_number >= 1", name="ck_document_version_positive"),
        sa.ForeignKeyConstraint(["document_id"], ["generated_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["edited_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "version_number", name="uq_document_version_num"),
    )
    op.create_index("ix_document_versions_id", "document_versions", ["id"], unique=False)
    op.create_index("ix_document_versions_document_id", "document_versions", ["document_id"], unique=False)

    # 15. approval_logs
    op.create_table(
        "approval_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("from_status", sa.String(length=40), nullable=False),
        sa.Column("to_status", sa.String(length=40), nullable=False),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "action IN ('SUBMIT','START_REVIEW','REQUEST_CHANGES','RESUBMIT','APPROVE','REJECT','CREATE_REVISION')",
            name="ck_approval_log_action",
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_id"], ["generated_documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_approval_logs_id", "approval_logs", ["id"], unique=False)
    op.create_index("ix_approval_logs_document_id", "approval_logs", ["document_id"], unique=False)
    op.create_index("ix_approval_logs_actor_id", "approval_logs", ["actor_id"], unique=False)

    # 16. reviewer_comments
    op.create_table(
        "reviewer_comments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=True),
        sa.Column("author_id", sa.Integer(), nullable=True),
        sa.Column("section_key", sa.String(length=120), nullable=True),
        sa.Column("comment_text", sa.Text(), nullable=False),
        sa.Column("comment_type", sa.String(length=40), server_default=sa.text("'remark'"), nullable=False),
        sa.Column("is_resolved", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("resolved_by", sa.Integer(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "comment_type IN ('remark','inline','change_request','rejection_reason')",
            name="ck_reviewer_comment_type",
        ),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_id"], ["generated_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolved_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reviewer_comments_id", "reviewer_comments", ["id"], unique=False)
    op.create_index("ix_reviewer_comments_document_id", "reviewer_comments", ["document_id"], unique=False)
    op.create_index("ix_reviewer_comments_author_id", "reviewer_comments", ["author_id"], unique=False)
    op.create_index("ix_reviewer_comments_is_deleted", "reviewer_comments", ["is_deleted"], unique=False)

    # 17. system_settings
    op.create_table(
        "system_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=120), nullable=False),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("value_json", JSON_TYPE, nullable=True),
        sa.Column("category", sa.String(length=60), server_default=sa.text("'general'"), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("is_public", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "category IN ('general','institution','academic','security','ai','export')",
            name="ck_system_settings_category",
        ),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_system_settings_id", "system_settings", ["id"], unique=False)
    op.create_index("ix_system_settings_key", "system_settings", ["key"], unique=True)
    op.create_index("ix_system_settings_category", "system_settings", ["category"], unique=False)


def downgrade() -> None:
    op.drop_table("system_settings")
    op.drop_table("reviewer_comments")
    op.drop_table("approval_logs")
    op.drop_table("document_versions")
    op.drop_table("generated_documents")
    op.drop_table("lesson_plans")
    op.drop_table("student_records")
    op.drop_table("subjects")
    op.drop_table("holidays")
    op.drop_table("academic_calendars")
    op.drop_table("faculty_details")
    op.drop_table("extracted_data")
    op.drop_table("uploaded_files")
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint("fk_templates_current_version_id", "templates", type_="foreignkey")
    op.drop_table("template_versions")
    op.drop_table("templates")
    op.drop_table("users")
    op.drop_table("roles")

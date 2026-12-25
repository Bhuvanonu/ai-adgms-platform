"""Phase 1 tests: verify all 17 ORM tables, constraints, relationships, seeding, and health endpoint."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.core.security import hash_password, verify_password
from app.core.seed import seed_initial_data
from app.main import app
from app.models import (
    AcademicCalendar,
    ApprovalLog,
    DocumentVersion,
    ExtractedData,
    FacultyDetail,
    GeneratedDocument,
    Holiday,
    LessonPlan,
    ReviewerComment,
    Role,
    StudentRecord,
    Subject,
    SystemSetting,
    Template,
    TemplateVersion,
    UploadedFile,
    User,
)


EXPECTED_TABLES = {
    "users",
    "roles",
    "templates",
    "template_versions",
    "uploaded_files",
    "extracted_data",
    "subjects",
    "faculty_details",
    "academic_calendars",
    "holidays",
    "lesson_plans",
    "generated_documents",
    "document_versions",
    "approval_logs",
    "reviewer_comments",
    "student_records",
    "system_settings",
}


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session, engine
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def test_all_17_tables_registered_and_created(db_session):
    _, engine = db_session
    inspector = inspect(engine)
    created_tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(created_tables)
    assert len(EXPECTED_TABLES) == 17


def test_seed_initial_data_is_idempotent(db_session):
    session, _ = db_session
    seed_initial_data(session)
    seed_initial_data(session)

    roles = session.query(Role).all()
    assert {r.name for r in roles} == {"admin", "faculty", "hod"}

    settings = session.query(SystemSetting).all()
    assert len(settings) >= 4


def test_password_hashing_never_stores_plaintext():
    hashed = hash_password("StrongPass@2026")
    assert hashed != "StrongPass@2026"
    assert verify_password("StrongPass@2026", hashed)
    assert not verify_password("WrongPass", hashed)


def test_core_relationships_and_constraints(db_session):
    session, _ = db_session
    seed_initial_data(session)

    faculty_role = session.query(Role).filter_by(name="faculty").one()
    user = User(
        email="prof.sharma@college.edu",
        username="sharma",
        full_name="Dr. Anita Sharma",
        password_hash=hash_password("SecurePass123!"),
        role_id=faculty_role.id,
        department="Computer Applications",
        employee_id="FAC-101",
    )
    session.add(user)
    session.flush()

    faculty = FacultyDetail(
        user_id=user.id,
        employee_code="FAC-101",
        name="Dr. Anita Sharma",
        email="prof.sharma@college.edu",
        designation="Associate Professor",
        department="Computer Applications",
    )
    session.add(faculty)

    calendar = AcademicCalendar(
        title="2026-27 Odd Semester",
        academic_year="2026-2027",
        semester="Odd",
        department="Computer Applications",
        start_date=date(2026, 7, 1),
        end_date=date(2026, 11, 30),
        working_days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        created_by=user.id,
    )
    session.add(calendar)
    session.flush()

    holiday = Holiday(
        calendar_id=calendar.id,
        holiday_date=date(2026, 8, 15),
        name="Independence Day",
        holiday_type="public",
    )
    session.add(holiday)

    template = Template(
        name="Standard Lesson Plan",
        code="LP-STD-01",
        document_type="lesson_plan",
        created_by=user.id,
    )
    session.add(template)
    session.flush()

    t_ver = TemplateVersion(
        template_id=template.id,
        version_number=1,
        template_format="json",
        structure_json={"sections": ["header", "schedule"]},
        placeholders=["{{college_name}}", "{{faculty_name}}", "{{subject_code}}"],
        created_by=user.id,
    )
    session.add(t_ver)
    session.flush()
    template.current_version_id = t_ver.id

    uploaded = UploadedFile(
        original_filename="mca301_syllabus.pdf",
        stored_filename="uuid_mca301_syllabus.pdf",
        file_path="uploads/uuid_mca301_syllabus.pdf",
        file_size=102400,
        mime_type="application/pdf",
        file_extension=".pdf",
        checksum_sha256="a" * 64,
        category="syllabus_pdf",
        uploaded_by=user.id,
    )
    session.add(uploaded)
    session.flush()

    extracted = ExtractedData(
        file_id=uploaded.id,
        extraction_type="syllabus",
        extraction_method="pymupdf",
        structured_json={"subject_code": "MCA301", "subject_name": "Data Analytics"},
    )
    session.add(extracted)
    session.flush()

    subject = Subject(
        subject_code="MCA301",
        subject_name="Data Analytics",
        department="Computer Applications",
        semester="Semester 3",
        academic_year="2026-2027",
        credits=4,
        total_hours=60,
        faculty_id=faculty.id,
        syllabus_data_id=extracted.id,
    )
    session.add(subject)
    session.flush()

    lesson_plan = LessonPlan(
        subject_id=subject.id,
        faculty_id=faculty.id,
        calendar_id=calendar.id,
        title="MCA301 Lesson Plan",
        start_date=date(2026, 7, 2),
        weekly_schedule={"Monday": 1, "Wednesday": 2},
        total_planned_hours=60,
        schedule_entries=[],
        created_by=user.id,
    )
    session.add(lesson_plan)
    session.flush()

    doc = GeneratedDocument(
        title="MCA301 Lesson Plan Document",
        document_type="lesson_plan",
        subject_id=subject.id,
        template_id=template.id,
        template_version_id=t_ver.id,
        lesson_plan_id=lesson_plan.id,
        created_by=user.id,
        content_json={"subject_code": "MCA301"},
    )
    session.add(doc)
    session.flush()

    doc_ver = DocumentVersion(
        document_id=doc.id,
        version_number=1,
        content_snapshot={"subject_code": "MCA301"},
        status_at_version="DRAFT",
        edited_by=user.id,
    )
    log = ApprovalLog(
        document_id=doc.id,
        version_number=1,
        actor_id=user.id,
        action="SUBMIT",
        from_status="DRAFT",
        to_status="SUBMITTED",
    )
    comment = ReviewerComment(
        document_id=doc.id,
        version_number=1,
        author_id=user.id,
        comment_text="Initial draft ready",
        comment_type="remark",
    )
    student = StudentRecord(
        roll_number="26MCA001",
        full_name="Rahul Verma",
        department="Computer Applications",
        semester="Semester 3",
        academic_year="2026-2027",
        subject_id=subject.id,
        source_file_id=uploaded.id,
    )
    session.add_all([doc_ver, log, comment, student])
    session.commit()

    assert doc.template_version.version_number == 1
    assert len(calendar.holidays) == 1
    assert subject.faculty.name == "Dr. Anita Sharma"


def test_duplicate_holiday_date_raises_integrity_error(db_session):
    session, _ = db_session
    calendar = AcademicCalendar(
        title="Test Calendar",
        academic_year="2026-2027",
        semester="Odd",
        start_date=date(2026, 7, 1),
        end_date=date(2026, 11, 30),
        working_days=["Monday"],
    )
    session.add(calendar)
    session.flush()

    session.add(Holiday(calendar_id=calendar.id, holiday_date=date(2026, 8, 15), name="H1"))
    session.commit()

    session.add(Holiday(calendar_id=calendar.id, holiday_date=date(2026, 8, 15), name="H2"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_health_endpoint_responds():
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code in (200, 503)
    body = response.json()
    assert "status" in body
    assert "database" in body


def test_alembic_initial_migration_creates_all_17_tables(tmp_path):
    from pathlib import Path
    from alembic import command
    from alembic.config import Config

    backend_dir = Path(__file__).resolve().parents[1]
    db_file = tmp_path / "alembic_test.db"

    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.attributes["sqlalchemy_url"] = f"sqlite:///{db_file.as_posix()}"

    command.upgrade(cfg, "head")

    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    inspector = inspect(engine)
    migrated_tables = set(inspector.get_table_names())
    engine.dispose()

    assert EXPECTED_TABLES.issubset(migrated_tables)

    command.downgrade(cfg, "base")
    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    remaining_tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert EXPECTED_TABLES.isdisjoint(remaining_tables)

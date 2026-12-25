"""Comprehensive pytest suite verifying Auth, RBAC, Template Engine, Parsers, Scheduler, CO-PO, Validation, Approvals, and DOCX/PDF Exports."""

from pathlib import Path
import tempfile
import zipfile
from docx import Document
from fastapi.testclient import TestClient
import pytest

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.seed import seed_initial_data
from app.main import app
from app.services.copo_engine import compute_co_attainment, compute_copo_averages
from app.services.docx_template_engine import (
    detect_placeholders,
    generate_merged_docx,
    generate_section_docx,
)
from app.services.lesson_scheduler import generate_lesson_plan_schedule
from app.services.pdf_service import generate_pdf_from_course_file
from app.services.syllabus_parser import parse_syllabus_text
from app.services.validation_service import validate_course_file


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_logos(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["database"] == "connected"

    for side in ("left", "right"):
        lr = client.get(f"/api/branding/logo/{side}")
        assert lr.status_code == 200
        assert lr.content.startswith(b"\x89PNG")


def test_auth_and_rbac(client: TestClient):
    # Unauthenticated blocked
    assert client.get("/api/course-files").status_code == 401

    admin_h = _login(client, "admin@ubdtce.ac.in", settings.SEED_ADMIN_PASSWORD)
    fac_h = _login(client, "faculty@ubdtce.ac.in", settings.SEED_FACULTY_PASSWORD)
    hod_h = _login(client, "hod@ubdtce.ac.in", settings.SEED_HOD_PASSWORD)

    assert client.get("/api/auth/me", headers=admin_h).json()["role"] == "admin"
    assert client.get("/api/auth/me", headers=fac_h).json()["role"] == "faculty"
    assert client.get("/api/auth/me", headers=hod_h).json()["role"] == "hod"

    # Faculty cannot access admin user listing
    assert client.get("/api/users", headers=fac_h).status_code == 403
    assert client.get("/api/users", headers=admin_h).status_code == 200


def test_placeholder_detection_on_master_template():
    res = detect_placeholders(settings.MASTER_TEMPLATE_PATH)
    assert res["summary"]["total_unique"] > 30
    assert "<FACULTY NAME>" in res["all_placeholders"]
    assert "<COURSE CODE>" in res["all_placeholders"]
    assert res["summary"]["tables"] == 51


def test_syllabus_parser_and_scheduler_and_copo():
    sample_text = """
    Course Code: MCA301
    Course Title: Advanced Data Analytics
    Semester: III
    Credits: 4
    Total Hours: 40
    L:T:P 3:0:1
    Course Learning Objectives:
    • Understand statistical modeling and predictive analytics.
    Module-1
    Introduction to Data Analytics: Data types, exploratory analysis; Data cleaning and transformation.
    Module-2
    Supervised Learning: Linear regression; Decision trees and model evaluation.
    Text Books:
    • Data Science for Business, Foster Provost, O'Reilly.
    Course Outcomes:
    CO1: Explain foundational analytics concepts. L2
    CO2: Apply supervised learning models to real datasets. L3
    """
    parsed = parse_syllabus_text(sample_text)
    assert parsed["subject_code"] == "MCA301"
    assert parsed["credits"] == 4
    assert len(parsed["modules"]) == 2
    assert len(parsed["course_outcomes"]) == 2

    sched = generate_lesson_plan_schedule(
        modules=parsed["modules"],
        start_date_str="2026-08-17",
        end_date_str="2026-10-30",
        working_days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        weekly_slots={"Monday": 1, "Wednesday": 1},
        holidays=["2026-08-17"],  # Monday holiday MUST be skipped!
        course_outcomes=parsed["course_outcomes"],
    )
    assert sched["total_classes"] >= 2
    assert all(e["planned_date"] != "17.08.2026" for e in sched["entries"])

    avg = compute_copo_averages({"CO1": {"PO1": 3, "PO2": 2}, "CO2": {"PO1": 2, "PO2": 3}})
    assert avg["averages"]["PO1"] == 2.5
    assert avg["averages"]["PO2"] == 2.5

    att = compute_co_attainment(cie_percentages={"CO1": 72, "CO2": 58}, see_percentage=65, indirect_feedback_score=22)
    assert att["co_attainment"]["CO1"]["target_met"] is True
    assert att["co_attainment"]["CO2"]["target_met"] is False


def test_end_to_end_course_file_exports_and_approval(client: TestClient):
    fac_h = _login(client, "faculty@ubdtce.ac.in", settings.SEED_FACULTY_PASSWORD)
    hod_h = _login(client, "hod@ubdtce.ac.in", settings.SEED_HOD_PASSWORD)

    payload = {
        "faculty_name": "Dr. Test Faculty",
        "academic_year": "2026-27",
        "batch": "2025-27",
        "term_type": "ODD",
        "semester": "III Sem",
        "section": "A Sec",
        "subject_code": "MCA301T",
        "subject_name": "Cloud Computing Systems",
        "short_name": "CCS",
        "ltp": "3:0:0",
        "credits": 3,
        "total_hours": 40,
        "sem_start_date": "17.08.2026",
        "sem_end_date": "07.12.2026",
        "sections_data": {
            "syllabus": {
                "objectives": ["Understand cloud service and deployment models."],
                "modules": [
                    {"module_number": 1, "module_name": "Cloud Fundamentals", "raw_content": "NIST model; Virtualization", "topics": [{"title": "NIST model"}, {"title": "Virtualization"}]},
                    {"module_number": 2, "module_name": "Cloud Security", "raw_content": "IAM; Encryption", "topics": [{"title": "IAM"}, {"title": "Encryption"}]},
                    {"module_number": 3, "module_name": "Containers", "raw_content": "Docker; Kubernetes", "topics": [{"title": "Docker"}, {"title": "Kubernetes"}]},
                    {"module_number": 4, "module_name": "Serverless", "raw_content": "Functions; Event triggers", "topics": [{"title": "Functions"}, {"title": "Event triggers"}]},
                    {"module_number": 5, "module_name": "Cloud Native", "raw_content": "Observability; FinOps", "topics": [{"title": "Observability"}, {"title": "FinOps"}]},
                ],
                "textbooks": ["Cloud Computing: Concepts, Technology & Architecture — Thomas Erl"],
                "web_links": ["https://nptel.ac.in/courses"],
                "course_outcomes": [
                    {"code": "CO1", "description": "Explain cloud architectures.", "blooms_level": "L2"},
                    {"code": "CO2", "description": "Apply security controls in cloud.", "blooms_level": "L3"},
                    {"code": "CO3", "description": "Deploy containerized workloads.", "blooms_level": "L3"},
                    {"code": "CO4", "description": "Build serverless workflows.", "blooms_level": "L3"},
                    {"code": "CO5", "description": "Analyze cloud reliability & cost.", "blooms_level": "L4"},
                ],
            },
            "students": [
                {"usn": "4UB25MC901", "name": "TEST STUDENT ONE"},
                {"usn": "4UB25MC902", "name": "TEST STUDENT TWO"},
            ],
            "cie_marks": {
                "4UB25MC901": {"ia1": 24, "ia2": 25, "assignment": 10, "project_work": 15},
                "4UB25MC902": {"ia1": 8, "ia2": 7, "assignment": 4, "project_work": 5},
            },
            "attendance": {"total_conducted": 40, "records": {"4UB25MC901": 38, "4UB25MC902": 26}},
            "result_analysis": {"appeared": 2, "passed": 2, "fcd": 1, "fc": 0, "sc": 1, "pass_class": 0, "fail": 0},
            "copo": {
                "matrix": {
                    "CO1": {"PO1": 3, "PO2": 2, "PSO1": 2},
                    "CO2": {"PO1": 2, "PO3": 3, "PSO1": 3},
                },
                "justifications": [{"co": "CO1", "po": "PO1", "level": 3, "justification": "Core architecture concepts."}],
            },
        },
    }

    create_res = client.post("/api/course-files", json=payload, headers=fac_h)
    assert create_res.status_code == 201, create_res.text
    cf_id = create_res.json()["id"]

    # Auto-generate lesson plan
    lp_res = client.post(
        f"/api/course-files/{cf_id}/generate-lesson-plan",
        json={"start_date": "2026-08-17", "end_date": "2026-12-07", "weekly_slots": {"Tuesday": 1, "Thursday": 1}},
        headers=fac_h,
    )
    assert lp_res.status_code == 200
    assert lp_res.json()["total_classes"] == 10

    # Download individual section DOCX & PDF (Section 5: Syllabus, Section 19: Supporting)
    for sno in (0, 5, 7, 8, 16, 17, 19):
        r_docx = client.get(f"/api/export/course-file/{cf_id}/section/{sno}?format=docx", headers=fac_h)
        assert r_docx.status_code == 200 and r_docx.content.startswith(b"PK")
        r_pdf = client.get(f"/api/export/course-file/{cf_id}/section/{sno}?format=pdf", headers=fac_h)
        assert r_pdf.status_code == 200 and r_pdf.content.startswith(b"%PDF")

    # Download Merged DOCX & check logos preserved byte-for-byte!
    m_docx = client.get(f"/api/export/course-file/{cf_id}/merged?format=docx", headers=fac_h)
    assert m_docx.status_code == 200 and m_docx.content.startswith(b"PK")
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tf:
        tf.write(m_docx.content)
        tmp_docx = tf.name
    with zipfile.ZipFile(settings.MASTER_TEMPLATE_PATH) as z_orig, zipfile.ZipFile(tmp_docx) as z_gen:
        assert z_gen.read("word/media/image1.png") == z_orig.read("word/media/image1.png")
        assert z_gen.read("word/media/image2.png") == z_orig.read("word/media/image2.png")
    doc_check = Document(tmp_docx)
    assert "MCA301T" in doc_check.tables[1].rows[4].cells[1].text
    assert "Dr. Test Faculty" in doc_check.tables[1].rows[0].cells[1].text
    Path(tmp_docx).unlink(missing_ok=True)

    # Download Merged PDF
    m_pdf = client.get(f"/api/export/course-file/{cf_id}/merged?format=pdf", headers=fac_h)
    assert m_pdf.status_code == 200 and m_pdf.content.startswith(b"%PDF")

    # Download ZIP of all 20 individual sections
    z_res = client.get(f"/api/export/course-file/{cf_id}/zip?format=docx", headers=fac_h)
    assert z_res.status_code == 200 and z_res.content.startswith(b"PK")

    # Validate & Submit -> HOD Review -> Approve -> Locked!
    assert client.post(f"/api/course-files/{cf_id}/validate", headers=fac_h).json()["can_submit"] is True
    assert client.post(f"/api/approvals/course-file/{cf_id}/submit", headers=fac_h).json()["status"] == "SUBMITTED"
    assert client.post(f"/api/approvals/course-file/{cf_id}/transition/approve", json={"remarks": "Verified"}, headers=hod_h).json()["is_locked"] is True

    # Editing locked approved file must fail with 409
    assert client.put(f"/api/course-files/{cf_id}", json={"subject_name": "Should Fail"}, headers=fac_h).status_code == 409

    # New revision unlocks as v2 DRAFT
    rev = client.post(f"/api/approvals/course-file/{cf_id}/new-revision", json={"remarks": "Update syllabus"}, headers=fac_h)
    assert rev.status_code == 200 and rev.json()["current_version"] == 2

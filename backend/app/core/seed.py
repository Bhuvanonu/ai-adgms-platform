"""Idempotent database seed helper for UBDTCE AI-ADGMS."""

from pathlib import Path
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models import (
    AcademicCalendar,
    AcademicYear,
    Department,
    FacultyDetail,
    Holiday,
    Role,
    SemesterRecord,
    SystemSetting,
    Template,
    TemplateVersion,
    User,
)

DEFAULT_ROLES = [
    {
        "name": "admin",
        "description": "System administrator with full user, template, calendar, and analytics access",
        "permissions": {
            "manage_users": True,
            "manage_templates": True,
            "manage_calendars": True,
            "view_all_documents": True,
            "manage_settings": True,
            "view_analytics": True,
        },
    },
    {
        "name": "faculty",
        "description": "Faculty member authorized to upload files, analyze syllabi, generate & edit course files",
        "permissions": {
            "upload_files": True,
            "analyze_syllabus": True,
            "generate_documents": True,
            "edit_own_documents": True,
            "submit_documents": True,
            "view_own_history": True,
        },
    },
    {
        "name": "hod",
        "description": "Head of Department / Reviewer authorized to review, comment, approve, or reject documents",
        "permissions": {
            "view_submitted_documents": True,
            "review_documents": True,
            "add_comments": True,
            "request_changes": True,
            "approve_documents": True,
            "reject_documents": True,
            "export_approved": True,
        },
    },
]

DEFAULT_SETTINGS = [
    {
        "key": "college_name",
        "value": settings.DEFAULT_COLLEGE_NAME,
        "category": "institution",
        "description": "Official institution name printed on academic document headers",
        "is_public": True,
    },
    {
        "key": "college_subtitle",
        "value": settings.DEFAULT_COLLEGE_SUBTITLE,
        "category": "institution",
        "description": "University affiliation subtitle",
        "is_public": True,
    },
    {
        "key": "college_code",
        "value": settings.DEFAULT_COLLEGE_CODE,
        "category": "institution",
        "description": "Short institutional code",
        "is_public": True,
    },
    {
        "key": "department_name",
        "value": settings.DEFAULT_DEPARTMENT,
        "category": "institution",
        "description": "Default department heading on course file templates",
        "is_public": True,
    },
    {
        "key": "institute_vision",
        "value": "To be a center of excellence in engineering education and research with an emphasis on regional and social needs.",
        "category": "institution",
        "description": "Official Vision of the Institute",
        "is_public": True,
    },
    {
        "key": "institute_mission",
        "value": "M1: TO impart quality technical education through practice based teaching learning process in the present and emerging technological scenario. | M2: To inculcate employability skills, research culture, entrepreneurship, and human values.",
        "category": "institution",
        "description": "Official Mission statements of the Institute",
        "is_public": True,
    },
    {
        "key": "default_working_days",
        "value": "Monday,Tuesday,Wednesday,Thursday,Friday,Saturday",
        "value_json": {"days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]},
        "category": "academic",
        "description": "Default institutional working weekdays",
        "is_public": True,
    },
    {
        "key": "max_upload_size_mb",
        "value": str(settings.MAX_UPLOAD_SIZE_MB),
        "category": "security",
        "description": "Maximum allowed upload size in megabytes",
        "is_public": False,
    },
]


def seed_initial_data(db: Session) -> None:
    """Insert default roles, UBDTCE settings, dev users, master template, and baseline academic setup."""
    roles_by_name = {}
    for role_data in DEFAULT_ROLES:
        existing = db.query(Role).filter(Role.name == role_data["name"]).first()
        if not existing:
            existing = Role(**role_data)
            db.add(existing)
            db.flush()
        roles_by_name[existing.name] = existing

    for setting_data in DEFAULT_SETTINGS:
        existing_setting = (
            db.query(SystemSetting).filter(SystemSetting.key == setting_data["key"]).first()
        )
        if not existing_setting:
            db.add(SystemSetting(**setting_data))

    # Department
    if not db.query(Department).filter(Department.code == "MCA").first():
        db.add(
            Department(
                code="MCA",
                name="DEPARTMENT OF MASTER OF COMPUTER APPLICATIONS",
                vision=(
                    "To serve as a catalyst for developing globally competent, pioneering computer "
                    "professionals, researchers, inventors, and entrepreneurs, thereby achieving success "
                    "and adding value to society."
                ),
                mission=[
                    "M1: To facilitate comprehensive development of an individual by establishing a progressive environment that encourages critical thinking, dynamism, and invention, thereby transforming them into globally competitive professionals.",
                    "M2: To provide adequate platforms to develop innovative abilities, practice ethical principles and cultivate as enduring learners.",
                    "M3: To enable students to develop competencies necessary for proficiently practicing their professions in response to the evolving demands of society.",
                ],
                peos=[
                    "To excel in identifying, comprehending, developing, analyzing, and resolving a diverse array of problems within the domain of Computer Applications.",
                    "To equip students with diverse computer abilities, including the analysis, design, and creation of innovative software solutions to fulfil industry requirements.",
                    "To inspire students to work toward lifelong learning, collaborate on projects, and become professional scientists in computing.",
                ],
                psos=[
                    "Analyze, create, develop, and optimize solutions using advanced web technologies, C++, Unix and shell programming, database management systems, Java, and Dot Net platforms.",
                    "To solve technical problems, apply ideas from fundamental computer science fields such as data structures, database management systems, operating systems, computer architecture, and software engineering.",
                ],
                pos=[f"PO{i}" for i in range(1, 9)],
            )
        )

    # Academic years & semesters
    for label, is_curr in [("2025-26", False), ("2026-27", True)]:
        if not db.query(AcademicYear).filter(AcademicYear.label == label).first():
            db.add(AcademicYear(label=label, is_current=is_curr))

    for name, num, term in [
        ("I Sem", 1, "ODD"),
        ("II Sem", 2, "EVEN"),
        ("III Sem", 3, "ODD"),
        ("IV Sem", 4, "EVEN"),
    ]:
        if not db.query(SemesterRecord).filter(SemesterRecord.name == name).first():
            db.add(SemesterRecord(name=name, number=num, term_type=term))

    # Default RBAC users (development convenience — configurable via env vars)
    dev_users = [
        ("admin@ubdtce.ac.in", "admin", "System Administrator", settings.SEED_ADMIN_PASSWORD, "admin", "ADM001"),
        ("faculty@ubdtce.ac.in", "faculty", "Faculty Member", settings.SEED_FACULTY_PASSWORD, "faculty", "FAC001"),
        ("hod@ubdtce.ac.in", "hod", "Chairman / HOD", settings.SEED_HOD_PASSWORD, "hod", "HOD001"),
    ]
    created_users = {}
    for email, username, full_name, pwd, role_name, emp_id in dev_users:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                email=email,
                username=username,
                full_name=full_name,
                password_hash=hash_password(pwd),
                role_id=roles_by_name[role_name].id,
                department="MCA",
                employee_id=emp_id,
                is_active=True,
            )
            db.add(user)
            db.flush()
        created_users[role_name] = user

    # Faculty profile linked to default faculty account
    faculty_user = created_users.get("faculty")
    if faculty_user and not db.query(FacultyDetail).filter(FacultyDetail.user_id == faculty_user.id).first():
        db.add(
            FacultyDetail(
                user_id=faculty_user.id,
                employee_code="FAC001",
                name=faculty_user.full_name,
                email=faculty_user.email,
                designation="Assistant Professor",
                department="MCA",
            )
        )

    # Register Master Blank UBDTCE Template
    master_path = Path(settings.MASTER_TEMPLATE_PATH)
    existing_tpl = db.query(Template).filter(Template.code == "UBDTCE_MCA_COURSE_FILE").first()
    if not existing_tpl and master_path.exists():
        tpl = Template(
            name="UBDTCE MCA Course File Master Template",
            code="UBDTCE_MCA_COURSE_FILE",
            document_type="course_file",
            description="Official 27-page UBDTCE MCA Course File blank institutional template preserving original logos, headers, borders, tables, and signature blocks across all 19 sections.",
            department="MCA",
            is_active=True,
            created_by=created_users["admin"].id if "admin" in created_users else None,
        )
        db.add(tpl)
        db.flush()

        from app.services.docx_template_engine import detect_placeholders

        placeholders_info = detect_placeholders(str(master_path))
        ver = TemplateVersion(
            template_id=tpl.id,
            version_number=1,
            template_format="docx",
            file_path=str(master_path),
            structure_json={
                "sections_count": 20,
                "placeholder_summary": placeholders_info["summary"],
            },
            placeholders=placeholders_info["all_placeholders"],
            changelog="Initial registration of official blank UBDTCE MCA Course File template.",
            created_by=created_users["admin"].id if "admin" in created_users else None,
        )
        db.add(ver)
        db.flush()
        tpl.current_version_id = ver.id

    # Seed one blank academic calendar framework (no fabricated marks/students!)
    from datetime import date

    if not db.query(AcademicCalendar).first():
        cal = AcademicCalendar(
            title="VTU / UBDTCE MCA Odd Semester Calendar 2026-27",
            academic_year="2026-27",
            semester="III Sem",
            department="MCA",
            start_date=date(2026, 8, 17),
            end_date=date(2026, 12, 7),
            working_days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
            is_active=True,
            created_by=created_users["admin"].id if "admin" in created_users else None,
        )
        db.add(cal)
        db.flush()
        for h_date, h_name, h_type in [
            (date(2026, 8, 27), "Ganesh Chaturthi", "public"),
            (date(2026, 10, 2), "Gandhi Jayanti", "public"),
            (date(2026, 10, 20), "Vijayadashami", "public"),
            (date(2026, 11, 1), "Kannada Rajyotsava", "public"),
            (date(2026, 11, 8), "Deepavali", "public"),
        ]:
            db.add(Holiday(calendar_id=cal.id, holiday_date=h_date, name=h_name, holiday_type=h_type))

    db.commit()


if __name__ == "__main__":
    from app.core.database import SessionLocal

    with SessionLocal() as session:
        seed_initial_data(session)
        print("Seeded roles, UBDTCE settings, dev users, master template, and calendar.")

"""Core 'Enter Details Once' Course File API routes."""

from copy import deepcopy
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, log_audit
from app.models.academic import AcademicCalendar
from app.models.course_file import CourseFile
from app.models.document import DocumentVersion, GeneratedDocument
from app.models.file_extraction import ExtractedData, UploadedFile
from app.models.template import Template
from app.models.user import User
from app.services.copo_engine import compute_co_attainment, compute_copo_averages
from app.services.docx_template_engine import _compute_cie_and_weak_bright
from app.services.lesson_scheduler import generate_lesson_plan_schedule
from app.services.student_parser import parse_students_file
from app.services.syllabus_parser import analyze_syllabus_file
from app.services.ubdtce_sections import UBDTCE_SECTIONS
from app.services.validation_service import validate_course_file

router = APIRouter(prefix="/course-files", tags=["Course Files"])


class CourseFileCreate(BaseModel):
    title: Optional[str] = None
    faculty_name: str = ""
    academic_year: str = "2026-27"
    batch: str = ""
    term_type: str = "ODD"
    semester: str = "III Sem"
    section: str = "A Sec"
    subject_code: str = ""
    sub_code: str = ""
    subject_name: str = ""
    short_name: str = ""
    course_type: str = "PCC"
    department: str = settings.DEFAULT_DEPARTMENT
    ltp: str = "3:0:0"
    credits: int = 3
    total_hours: int = 40
    cie_marks_max: int = 50
    see_marks_max: int = 50
    exam_hours: int = 3
    sem_start_date: Optional[str] = None
    sem_end_date: Optional[str] = None
    test1_schedule: Optional[str] = None
    test2_schedule: Optional[str] = None
    calendar_id: Optional[int] = None
    sections_data: Dict[str, Any] = Field(default_factory=dict)


class CourseFileUpdate(BaseModel):
    title: Optional[str] = None
    faculty_name: Optional[str] = None
    academic_year: Optional[str] = None
    batch: Optional[str] = None
    term_type: Optional[str] = None
    semester: Optional[str] = None
    section: Optional[str] = None
    subject_code: Optional[str] = None
    sub_code: Optional[str] = None
    subject_name: Optional[str] = None
    short_name: Optional[str] = None
    course_type: Optional[str] = None
    department: Optional[str] = None
    ltp: Optional[str] = None
    credits: Optional[int] = None
    total_hours: Optional[int] = None
    cie_marks_max: Optional[int] = None
    see_marks_max: Optional[int] = None
    exam_hours: Optional[int] = None
    sem_start_date: Optional[str] = None
    sem_end_date: Optional[str] = None
    test1_schedule: Optional[str] = None
    test2_schedule: Optional[str] = None
    calendar_id: Optional[int] = None
    sections_data: Optional[Dict[str, Any]] = None
    change_summary: Optional[str] = "Updated course file details"


class LessonPlanGenRequest(BaseModel):
    start_date: str
    end_date: str
    working_days: List[str] = Field(default_factory=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
    weekly_slots: Dict[str, int] = Field(default_factory=lambda: {"Tuesday": 1, "Wednesday": 1, "Thursday": 1})
    calendar_id: Optional[int] = None
    extra_holidays: List[str] = Field(default_factory=list)


class CoPoCalcRequest(BaseModel):
    matrix: Dict[str, Dict[str, Any]]
    cie_percentages: Optional[Dict[str, float]] = None
    see_percentage: Optional[float] = None
    indirect_feedback_score: Optional[float] = None


def course_file_to_dict(cf: CourseFile) -> Dict[str, Any]:
    return {
        "id": cf.id,
        "title": cf.title,
        "faculty_name": cf.faculty_name,
        "academic_year": cf.academic_year,
        "batch": cf.batch,
        "term_type": cf.term_type,
        "semester": cf.semester,
        "section": cf.section,
        "subject_code": cf.subject_code,
        "sub_code": cf.sub_code,
        "subject_name": cf.subject_name,
        "short_name": cf.short_name,
        "course_type": cf.course_type,
        "department": cf.department,
        "ltp": cf.ltp,
        "credits": cf.credits,
        "total_hours": cf.total_hours,
        "cie_marks_max": cf.cie_marks_max,
        "see_marks_max": cf.see_marks_max,
        "exam_hours": cf.exam_hours,
        "sem_start_date": cf.sem_start_date,
        "sem_end_date": cf.sem_end_date,
        "test1_schedule": cf.test1_schedule,
        "test2_schedule": cf.test2_schedule,
        "calendar_id": cf.calendar_id,
        "template_id": cf.template_id,
        "template_version_id": cf.template_version_id,
        "document_id": cf.document_id,
        "syllabus_file_id": cf.syllabus_file_id,
        "student_list_file_id": cf.student_list_file_id,
        "sections_data": cf.sections_data or {},
        "status": cf.status,
        "validation_status": cf.validation_status,
        "current_version": cf.current_version,
        "is_locked": cf.is_locked,
        "created_by": cf.created_by,
        "created_at": cf.created_at.isoformat() if cf.created_at else None,
        "updated_at": cf.updated_at.isoformat() if cf.updated_at else None,
    }


def _check_access(cf: CourseFile, user: User, write: bool = False):
    role = user.role.name.lower() if user.role else ""
    if role == "admin":
        return
    if role == "hod":
        if write:
            raise HTTPException(status_code=403, detail="HOD role is read-only for course file authoring")
        return
    if cf.created_by != user.id:
        raise HTTPException(status_code=403, detail="You do not have access to this course file")
    if write and cf.is_locked:
        raise HTTPException(status_code=409, detail="Approved course file is locked. Create a new revision to edit.")


def _section_readiness(cf_dict: Dict[str, Any]) -> List[Dict[str, Any]]:
    sec = cf_dict.get("sections_data") or {}
    has_master = all(cf_dict.get(k) for k in ("faculty_name", "subject_code", "subject_name", "academic_year"))
    has_syl = bool((sec.get("syllabus") or {}).get("modules"))
    has_students = bool(sec.get("students"))
    has_lp = bool((sec.get("lesson_plan") or {}).get("entries"))
    has_marks = bool(sec.get("cie_marks"))
    has_att = bool((sec.get("attendance") or {}).get("records"))
    has_ra = int((sec.get("result_analysis") or {}).get("appeared") or 0) > 0
    has_copo = bool((sec.get("copo") or {}).get("matrix"))
    att_files = sec.get("attachments") or {}

    statuses = {
        0: "ready" if has_master else "needs_data",
        1: "ready",
        2: "ready",
        3: "ready" if att_files.get("calendar_image") else "manual_optional",
        4: "ready" if (sec.get("timetable") or {}).get("faculty_grid") else "needs_data",
        5: "ready" if has_syl else "needs_data",
        6: "ready" if (has_syl or (sec.get("materials") or {}).get("video_links")) else "needs_data",
        7: "ready" if has_lp else "needs_data",
        8: "ready" if has_students else "needs_data",
        9: "ready" if ((sec.get("ia1_paper") or {}).get("questions") or (sec.get("ia2_paper") or {}).get("questions")) else "needs_data",
        10: "ready" if has_marks else "needs_data",
        11: "ready" if has_marks else "needs_data",
        12: "ready" if ((sec.get("assignment1") or {}).get("questions") or (sec.get("assignment2") or {}).get("questions")) else "needs_data",
        13: "ready" if ((sec.get("cocurricular") or {}).get("activities") or (sec.get("cocurricular") or {}).get("gaps")) else "needs_data",
        14: "ready" if att_files.get("see_paper_image") else "manual_optional",
        15: "ready" if has_att else "needs_data",
        16: "ready" if has_ra else "needs_data",
        17: "ready" if has_copo else "needs_data",
        18: "ready" if att_files.get("feedback_image") else "manual_optional",
        19: "ready",
    }
    return [
        {
            **{k: v for k, v in s.items() if k != "body_ranges"},
            "readiness": statuses.get(s["section_no"], "needs_data"),
        }
        for s in UBDTCE_SECTIONS
    ]


@router.get("/sections-catalog")
def get_sections_catalog(current_user: User = Depends(get_current_user)):
    return [{k: v for k, v in s.items() if k != "body_ranges"} for s in UBDTCE_SECTIONS]


@router.get("")
def list_course_files(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    q = db.query(CourseFile).filter(CourseFile.is_deleted.is_(False))
    if current_user.role.name == "faculty":
        q = q.filter(CourseFile.created_by == current_user.id)
    rows = q.order_by(CourseFile.updated_at.desc()).all()
    items = []
    for cf in rows:
        d = course_file_to_dict(cf)
        sec_list = _section_readiness(d)
        d["ready_sections_count"] = sum(1 for s in sec_list if s["readiness"] == "ready")
        d["total_sections_count"] = len(sec_list)
        d["students_count"] = len((d.get("sections_data") or {}).get("students") or [])
        items.append(d)
    return items


@router.post("", status_code=status.HTTP_201_CREATED)
def create_course_file(
    payload: CourseFileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    master_tpl = db.query(Template).filter(Template.code == "UBDTCE_MCA_COURSE_FILE", Template.is_deleted.is_(False)).first()
    title = payload.title or f"{payload.subject_code or 'COURSE'} — {payload.subject_name or 'New Course File'} ({payload.academic_year})"
    cf = CourseFile(
        title=title.strip(),
        faculty_name=payload.faculty_name or current_user.full_name,
        academic_year=payload.academic_year,
        batch=payload.batch,
        term_type=payload.term_type.upper(),
        semester=payload.semester,
        section=payload.section,
        subject_code=payload.subject_code.upper(),
        sub_code=(payload.sub_code or payload.subject_code).upper(),
        subject_name=payload.subject_name,
        short_name=payload.short_name,
        course_type=payload.course_type,
        department=payload.department,
        ltp=payload.ltp,
        credits=payload.credits,
        total_hours=payload.total_hours,
        cie_marks_max=payload.cie_marks_max,
        see_marks_max=payload.see_marks_max,
        exam_hours=payload.exam_hours,
        sem_start_date=payload.sem_start_date,
        sem_end_date=payload.sem_end_date,
        test1_schedule=payload.test1_schedule,
        test2_schedule=payload.test2_schedule,
        calendar_id=payload.calendar_id,
        template_id=master_tpl.id if master_tpl else None,
        template_version_id=master_tpl.current_version_id if master_tpl else None,
        sections_data=payload.sections_data or {},
        status="DRAFT",
        created_by=current_user.id,
    )
    db.add(cf)
    db.flush()

    # Link a GeneratedDocument record so approvals & version history integrate uniformly
    gdoc = GeneratedDocument(
        title=cf.title,
        document_type="course_file",
        template_id=cf.template_id,
        template_version_id=cf.template_version_id,
        created_by=current_user.id,
        status="DRAFT",
        current_version_number=1,
        content_json=course_file_to_dict(cf),
    )
    db.add(gdoc)
    db.flush()
    cf.document_id = gdoc.id
    db.add(
        DocumentVersion(
            document_id=gdoc.id,
            version_number=1,
            content_snapshot=course_file_to_dict(cf),
            status_at_version="DRAFT",
            change_summary="Initial course file creation",
            edited_by=current_user.id,
        )
    )
    log_audit(db, actor=current_user, action="COURSE_FILE_CREATED", entity_type="course_file", entity_id=cf.id)
    db.commit()
    db.refresh(cf)
    d = course_file_to_dict(cf)
    d["sections_status"] = _section_readiness(d)
    return d


@router.get("/{cf_id}")
def get_course_file(
    cf_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=False)
    d = course_file_to_dict(cf)
    d["sections_status"] = _section_readiness(d)
    sec = d.get("sections_data") or {}
    marks_in = sec.get("cie_marks") or {}
    marks_map = ({r["usn"]: r for r in marks_in if r.get("usn")} if isinstance(marks_in, list) else marks_in)
    computed, bright, weak = _compute_cie_and_weak_bright(sec.get("students") or [], marks_map)
    d["computed_cie"] = {"all": computed, "bright": bright, "weak": weak}
    return d


@router.put("/{cf_id}")
def update_course_file(
    cf_id: int,
    payload: CourseFileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=True)

    update_fields = payload.model_dump(exclude_unset=True, exclude={"change_summary", "sections_data"})
    for k, v in update_fields.items():
        if v is not None:
            setattr(cf, k, v)
    if payload.sections_data is not None:
        merged = deepcopy(cf.sections_data or {})
        merged.update(payload.sections_data)
        cf.sections_data = merged

    if not payload.title and (cf.subject_code or cf.subject_name):
        cf.title = f"{cf.subject_code} — {cf.subject_name} ({cf.academic_year})".strip(" —()")

    # Snapshot updated state into linked GeneratedDocument
    if cf.document_id:
        gdoc = db.query(GeneratedDocument).filter(GeneratedDocument.id == cf.document_id).first()
        if gdoc:
            gdoc.title = cf.title
            gdoc.content_json = course_file_to_dict(cf)

    # Re-evaluate validation status silently
    cal_holidays = []
    if cf.calendar_id:
        cal = db.query(AcademicCalendar).options(joinedload(AcademicCalendar.holidays)).filter(AcademicCalendar.id == cf.calendar_id).first()
        if cal:
            cal_holidays = [h.holiday_date.isoformat() for h in cal.holidays]
    val = validate_course_file(course_file_to_dict(cf), holiday_dates=cal_holidays)
    cf.validation_status = val["status"]

    db.commit()
    db.refresh(cf)
    d = course_file_to_dict(cf)
    d["sections_status"] = _section_readiness(d)
    d["validation"] = val
    return d


@router.post("/{cf_id}/upload-syllabus")
def upload_and_apply_syllabus(
    cf_id: int,
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=True)

    uf = db.query(UploadedFile).filter(UploadedFile.id == file_id, UploadedFile.is_deleted.is_(False)).first()
    if not uf:
        raise HTTPException(status_code=404, detail="Uploaded syllabus file not found")

    parsed = analyze_syllabus_file(uf.file_path)
    cf.syllabus_file_id = uf.id
    # Save extraction history
    ext_rec = ExtractedData(
        file_id=uf.id,
        extraction_type="syllabus",
        extraction_method=parsed.get("extraction_method", "rule_based"),
        raw_text=parsed.get("raw_text", ""),
        structured_json={k: v for k, v in parsed.items() if k != "raw_text"},
        validation_warnings=[{"message": w} for w in parsed.get("warnings", [])],
        confidence_score=parsed.get("confidence_score", 0.0),
    )
    db.add(ext_rec)
    uf.processing_status = "processed"

    # Auto-apply extracted fields into master Course File (never overwrite non-empty user values with empty!)
    if parsed.get("subject_code"):
        cf.subject_code = parsed["subject_code"]
        if not cf.sub_code:
            cf.sub_code = parsed["subject_code"]
    if parsed.get("subject_name"):
        cf.subject_name = parsed["subject_name"]
    if parsed.get("semester") and not cf.semester:
        cf.semester = parsed["semester"]
    if parsed.get("credits"):
        cf.credits = int(parsed["credits"])
    if parsed.get("ltp"):
        cf.ltp = parsed["ltp"]
    if parsed.get("total_hours"):
        cf.total_hours = int(parsed["total_hours"])
    if parsed.get("cie_marks"):
        cf.cie_marks_max = int(parsed["cie_marks"])
    if parsed.get("see_marks"):
        cf.see_marks_max = int(parsed["see_marks"])
    if parsed.get("exam_hours"):
        cf.exam_hours = int(parsed["exam_hours"])

    sec = deepcopy(cf.sections_data or {})
    sec["syllabus"] = {
        "objectives": parsed.get("objectives", []),
        "modules": parsed.get("modules", []),
        "textbooks": parsed.get("textbooks", []),
        "web_links": parsed.get("web_links", []),
        "course_outcomes": parsed.get("course_outcomes", []),
    }
    if parsed.get("textbooks") or parsed.get("web_links"):
        sec["materials"] = {
            **(sec.get("materials") or {}),
            "textbooks": parsed.get("textbooks", []),
            "video_links": parsed.get("web_links", []),
        }
    if parsed.get("course_outcomes"):
        sec["copo"] = {
            **(sec.get("copo") or {}),
            "course_outcomes": parsed.get("course_outcomes", []),
        }
    cf.sections_data = sec
    if cf.subject_code or cf.subject_name:
        cf.title = f"{cf.subject_code} — {cf.subject_name} ({cf.academic_year})".strip(" —()")
    db.commit()
    db.refresh(cf)
    return {
        "extraction": parsed,
        "course_file": course_file_to_dict(cf),
        "sections_status": _section_readiness(course_file_to_dict(cf)),
    }


@router.post("/{cf_id}/import-students")
def import_students_to_course_file(
    cf_id: int,
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=True)

    uf = db.query(UploadedFile).filter(UploadedFile.id == file_id, UploadedFile.is_deleted.is_(False)).first()
    if not uf:
        raise HTTPException(status_code=404, detail="Uploaded student list file not found")

    parsed = parse_students_file(uf.file_path)
    cf.student_list_file_id = uf.id
    uf.processing_status = "processed"
    if parsed.get("students"):
        sec = deepcopy(cf.sections_data or {})
        sec["students"] = parsed["students"]
        cf.sections_data = sec
    db.commit()
    db.refresh(cf)
    return {
        "import_result": parsed,
        "course_file": course_file_to_dict(cf),
        "sections_status": _section_readiness(course_file_to_dict(cf)),
    }


@router.post("/{cf_id}/attach-section-file")
def attach_section_file(
    cf_id: int,
    attachment_key: str,
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if attachment_key not in {"calendar_image", "see_paper_image", "feedback_image"}:
        raise HTTPException(status_code=400, detail="Invalid attachment_key")
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=True)
    uf = db.query(UploadedFile).filter(UploadedFile.id == file_id, UploadedFile.is_deleted.is_(False)).first()
    if not uf:
        raise HTTPException(status_code=404, detail="Uploaded file not found")

    sec = deepcopy(cf.sections_data or {})
    att = dict(sec.get("attachments") or {})
    att[attachment_key] = uf.file_path
    att[f"{attachment_key}_name"] = uf.original_filename
    att[f"{attachment_key}_id"] = uf.id
    sec["attachments"] = att
    cf.sections_data = sec
    db.commit()
    db.refresh(cf)
    return {"message": f"Attached {uf.original_filename} to {attachment_key}", "attachments": att}


@router.post("/{cf_id}/generate-lesson-plan")
def auto_generate_lesson_plan(
    cf_id: int,
    payload: LessonPlanGenRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=True)

    holidays = list(payload.extra_holidays)
    cal_id = payload.calendar_id or cf.calendar_id
    if cal_id:
        cal = db.query(AcademicCalendar).options(joinedload(AcademicCalendar.holidays)).filter(AcademicCalendar.id == cal_id).first()
        if cal:
            holidays.extend(h.holiday_date.isoformat() for h in cal.holidays)

    sec = deepcopy(cf.sections_data or {})
    syllabus = sec.get("syllabus") or {}
    result = generate_lesson_plan_schedule(
        modules=syllabus.get("modules") or [],
        start_date_str=payload.start_date,
        end_date_str=payload.end_date,
        working_days=payload.working_days,
        weekly_slots=payload.weekly_slots,
        holidays=holidays,
        course_outcomes=syllabus.get("course_outcomes") or [],
        total_hours=cf.total_hours,
    )
    lp = dict(sec.get("lesson_plan") or {})
    lp["entries"] = result["entries"]
    lp["weekly_slots"] = payload.weekly_slots
    lp["working_days"] = payload.working_days
    sec["lesson_plan"] = lp
    cf.sections_data = sec
    cf.sem_start_date = payload.start_date
    cf.sem_end_date = payload.end_date
    db.commit()
    return result


@router.post("/{cf_id}/copo-calculate")
def calculate_copo(
    cf_id: int,
    payload: CoPoCalcRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=False)
    avg_res = compute_copo_averages(payload.matrix)
    att_res = None
    if payload.cie_percentages:
        att_res = compute_co_attainment(
            cie_percentages=payload.cie_percentages,
            see_percentage=payload.see_percentage,
            indirect_feedback_score=payload.indirect_feedback_score,
        )
    return {**avg_res, "attainment": att_res}


@router.post("/{cf_id}/validate")
def validate_cf(
    cf_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=False)
    holidays = []
    if cf.calendar_id:
        cal = db.query(AcademicCalendar).options(joinedload(AcademicCalendar.holidays)).filter(AcademicCalendar.id == cf.calendar_id).first()
        if cal:
            holidays = [h.holiday_date.isoformat() for h in cal.holidays]
    result = validate_course_file(course_file_to_dict(cf), holiday_dates=holidays)
    cf.validation_status = result["status"]
    db.commit()
    return result


@router.delete("/{cf_id}")
def delete_course_file(
    cf_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=True)
    cf.soft_delete()
    db.commit()
    return {"message": "Course file soft-deleted"}

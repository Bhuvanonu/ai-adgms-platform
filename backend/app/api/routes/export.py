"""Export routes for individual sections (0..19), merged Course File (DOCX/PDF), and ZIP bundle."""

from pathlib import Path
import re
import zipfile

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.routes.course_files import _check_access, course_file_to_dict
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, log_audit
from app.models.course_file import CourseFile
from app.models.template import TemplateVersion
from app.models.user import User
from app.services.docx_template_engine import generate_merged_docx, generate_section_docx
from app.services.pdf_service import generate_pdf_from_course_file
from app.services.ubdtce_sections import SECTION_MAP, UBDTCE_SECTIONS

router = APIRouter(prefix="/export", tags=["Exports"])


def _safe_slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]+", "_", (text or "COURSE").strip()).strip("_")[:48] or "COURSE"


def _resolve_template_path(db: Session, cf: CourseFile) -> str:
    if cf.template_version_id:
        tv = db.query(TemplateVersion).filter(TemplateVersion.id == cf.template_version_id).first()
        if tv and tv.file_path and Path(tv.file_path).exists():
            return tv.file_path
    return settings.MASTER_TEMPLATE_PATH


@router.get("/course-file/{cf_id}/section/{section_no}")
def export_single_section(
    cf_id: int,
    section_no: int,
    format: str = Query("docx", pattern="^(docx|pdf)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if section_no not in SECTION_MAP:
        raise HTTPException(status_code=400, detail="section_no must be between 0 and 19")
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=False)

    data = course_file_to_dict(cf)
    tpl_path = _resolve_template_path(db, cf)
    slug = SECTION_MAP[section_no]["slug"]
    code = _safe_slug(cf.subject_code or cf.title)
    out_dir = Path(settings.GENERATED_DOCS_DIR) / f"cf_{cf.id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    docx_file = out_dir / f"{section_no:02d}_{slug}_{code}.docx"

    generate_section_docx(data, section_no, str(docx_file), template_path=tpl_path)
    log_audit(db, actor=current_user, action="EXPORT_SECTION", entity_type="course_file", entity_id=cf.id, details={"section_no": section_no, "format": format})
    db.commit()

    if format == "docx":
        return FileResponse(
            path=str(docx_file),
            filename=docx_file.name,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    pdf_file = out_dir / f"{section_no:02d}_{slug}_{code}.pdf"
    _, engine = generate_pdf_from_course_file(data, str(pdf_file), docx_path=str(docx_file), section_no=section_no)
    return FileResponse(
        path=str(pdf_file),
        filename=pdf_file.name,
        media_type="application/pdf",
        headers={"X-PDF-Engine": engine},
    )


@router.get("/course-file/{cf_id}/merged")
def export_merged_course_file(
    cf_id: int,
    format: str = Query("docx", pattern="^(docx|pdf)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=False)

    data = course_file_to_dict(cf)
    tpl_path = _resolve_template_path(db, cf)
    code = _safe_slug(cf.subject_code or cf.title)
    ay = _safe_slug(cf.academic_year)
    out_dir = Path(settings.GENERATED_DOCS_DIR) / f"cf_{cf.id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    docx_file = out_dir / f"UBDTCE_Course_File_{code}_{ay}_Complete.docx"

    generate_merged_docx(data, str(docx_file), template_path=tpl_path)
    log_audit(db, actor=current_user, action="EXPORT_MERGED", entity_type="course_file", entity_id=cf.id, details={"format": format})
    db.commit()

    if format == "docx":
        return FileResponse(
            path=str(docx_file),
            filename=docx_file.name,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    pdf_file = out_dir / f"UBDTCE_Course_File_{code}_{ay}_Complete.pdf"
    _, engine = generate_pdf_from_course_file(data, str(pdf_file), docx_path=str(docx_file), section_no=None)
    return FileResponse(
        path=str(pdf_file),
        filename=pdf_file.name,
        media_type="application/pdf",
        headers={"X-PDF-Engine": engine},
    )


@router.get("/course-file/{cf_id}/zip")
def export_all_sections_zip(
    cf_id: int,
    format: str = Query("docx", pattern="^(docx|pdf|both)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    _check_access(cf, current_user, write=False)

    data = course_file_to_dict(cf)
    tpl_path = _resolve_template_path(db, cf)
    code = _safe_slug(cf.subject_code or cf.title)
    out_dir = Path(settings.GENERATED_DOCS_DIR) / f"cf_{cf.id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_file = out_dir / f"UBDTCE_Course_File_{code}_All_Sections_{format}.zip"

    with zipfile.ZipFile(zip_file, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for sec in UBDTCE_SECTIONS:
            sno = sec["section_no"]
            slug = sec["slug"]
            d_path = out_dir / f"{sno:02d}_{slug}_{code}.docx"
            generate_section_docx(data, sno, str(d_path), template_path=tpl_path)
            if format in {"docx", "both"}:
                zf.write(d_path, arcname=f"sections_docx/{d_path.name}")
            if format in {"pdf", "both"}:
                p_path = out_dir / f"{sno:02d}_{slug}_{code}.pdf"
                generate_pdf_from_course_file(data, str(p_path), docx_path=str(d_path), section_no=sno)
                zf.write(p_path, arcname=f"sections_pdf/{p_path.name}")

    log_audit(db, actor=current_user, action="EXPORT_ZIP", entity_type="course_file", entity_id=cf.id, details={"format": format})
    db.commit()
    return FileResponse(path=str(zip_file), filename=zip_file.name, media_type="application/zip")

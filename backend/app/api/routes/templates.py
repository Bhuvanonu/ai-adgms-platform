"""Master template upload, versioning, placeholder detection, and download routes."""

import json
from pathlib import Path
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, log_audit, require_roles
from app.models.template import Template, TemplateVersion
from app.models.user import User
from app.services.docx_template_engine import detect_placeholders

router = APIRouter(prefix="/templates", tags=["Templates"])


def _serialize(t: Template) -> dict:
    cv = t.current_version
    return {
        "id": t.id,
        "name": t.name,
        "code": t.code,
        "document_type": t.document_type,
        "description": t.description,
        "department": t.department,
        "is_active": t.is_active,
        "current_version_id": t.current_version_id,
        "current_version_number": cv.version_number if cv else None,
        "template_format": cv.template_format if cv else None,
        "placeholders_count": len(cv.placeholders) if cv and cv.placeholders else 0,
        "placeholders": cv.placeholders if cv else [],
        "structure_json": cv.structure_json if cv else None,
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "template_format": v.template_format,
                "placeholders_count": len(v.placeholders or []),
                "changelog": v.changelog,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in (t.versions or [])
        ],
        "created_at": t.created_at.isoformat() if t.created_at else None,
    }


@router.get("")
def list_templates(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(Template)
        .options(joinedload(Template.current_version), joinedload(Template.versions))
        .filter(Template.is_deleted.is_(False))
        .order_by(Template.created_at.desc())
        .all()
    )
    return [_serialize(t) for t in rows]


@router.get("/{template_id}")
def get_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    t = (
        db.query(Template)
        .options(joinedload(Template.current_version), joinedload(Template.versions))
        .filter(Template.id == template_id, Template.is_deleted.is_(False))
        .first()
    )
    if not t:
        raise HTTPException(status_code=404, detail="Template not found")
    return _serialize(t)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_template(
    file: UploadFile = File(...),
    name: str = Form(...),
    code: str = Form(...),
    document_type: str = Form("course_file"),
    department: str = Form("MCA"),
    description: Optional[str] = Form(None),
    changelog: Optional[str] = Form("Uploaded new master template version"),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    orig = Path(file.filename or "template.docx").name
    ext = Path(orig).suffix.lower()
    if ext not in {".docx", ".json"}:
        raise HTTPException(status_code=400, detail="Only .docx and .json templates are allowed")

    settings.ensure_storage_directories()
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = Path(settings.UPLOAD_DIR) / "templates" / safe_name
    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Template exceeds max allowed file size")
    dest.write_bytes(content)

    # Detect placeholders
    if ext == ".docx":
        if not content.startswith(b"PK"):
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Uploaded file is not a valid DOCX archive")
        detected = detect_placeholders(str(dest))
        placeholders = detected["all_placeholders"]
        struct = detected
        fmt = "docx"
    else:
        try:
            parsed = json.loads(content.decode("utf-8"))
        except Exception:
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Invalid JSON template file")
        placeholders = parsed.get("placeholders", []) if isinstance(parsed, dict) else []
        struct = parsed
        fmt = "json"

    code_norm = code.strip().upper().replace(" ", "_")
    tpl = db.query(Template).filter(Template.code == code_norm, Template.is_deleted.is_(False)).first()
    if not tpl:
        tpl = Template(
            name=name.strip(),
            code=code_norm,
            document_type=document_type,
            description=description,
            department=department,
            is_active=True,
            created_by=admin.id,
        )
        db.add(tpl)
        db.flush()
        next_ver = 1
    else:
        existing_max = max((v.version_number for v in tpl.versions), default=0)
        next_ver = existing_max + 1
        tpl.name = name.strip()
        if description is not None:
            tpl.description = description

    ver = TemplateVersion(
        template_id=tpl.id,
        version_number=next_ver,
        template_format=fmt,
        file_path=str(dest),
        structure_json=struct,
        placeholders=placeholders,
        changelog=changelog,
        created_by=admin.id,
    )
    db.add(ver)
    db.flush()
    tpl.current_version_id = ver.id

    log_audit(db, actor=admin, action="TEMPLATE_UPLOADED", entity_type="template", entity_id=tpl.id, details={"version": next_ver, "format": fmt, "placeholders": len(placeholders)})
    db.commit()
    db.refresh(tpl)
    return _serialize(
        db.query(Template).options(joinedload(Template.current_version), joinedload(Template.versions)).filter(Template.id == tpl.id).first()
    )


@router.patch("/{template_id}/toggle")
def toggle_template(
    template_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    tpl = db.query(Template).filter(Template.id == template_id, Template.is_deleted.is_(False)).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    tpl.is_active = not tpl.is_active
    db.commit()
    return {"id": tpl.id, "is_active": tpl.is_active}


@router.get("/{template_id}/download")
def download_template(
    template_id: int,
    version_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = db.query(Template).options(joinedload(Template.current_version)).filter(Template.id == template_id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    ver = db.query(TemplateVersion).filter(TemplateVersion.id == version_id).first() if version_id else tpl.current_version
    if not ver or not ver.file_path or not Path(ver.file_path).exists():
        raise HTTPException(status_code=404, detail="Template file not found on disk")
    return FileResponse(
        path=ver.file_path,
        filename=f"{tpl.code}_v{ver.version_number}.{ver.template_format}",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document" if ver.template_format == "docx" else "application/json",
    )

"""Secure multi-format file upload & retrieval routes."""

import hashlib
import mimetypes
from pathlib import Path
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, log_audit
from app.models.file_extraction import UploadedFile
from app.models.user import User

router = APIRouter(prefix="/uploads", tags=["Uploads"])


def _verify_magic_bytes(ext: str, content: bytes) -> bool:
    if len(content) < 4:
        return False
    if ext == ".pdf":
        return content.startswith(b"%PDF")
    if ext in {".docx", ".xlsx"}:
        return content.startswith(b"PK")
    if ext == ".png":
        return content.startswith(b"\x89PNG")
    if ext in {".jpg", ".jpeg"}:
        return content.startswith(b"\xff\xd8\xff")
    return True


def _serialize(f: UploadedFile) -> dict:
    return {
        "id": f.id,
        "original_filename": f.original_filename,
        "file_size": f.file_size,
        "mime_type": f.mime_type,
        "file_extension": f.file_extension,
        "checksum_sha256": f.checksum_sha256,
        "category": f.category,
        "processing_status": f.processing_status,
        "error_message": f.error_message,
        "created_at": f.created_at.isoformat() if f.created_at else None,
    }


@router.get("")
def list_uploads(
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(UploadedFile).filter(UploadedFile.is_deleted.is_(False))
    if current_user.role.name not in {"admin", "hod"}:
        q = q.filter(UploadedFile.uploaded_by == current_user.id)
    if category:
        q = q.filter(UploadedFile.category == category)
    return [_serialize(f) for f in q.order_by(UploadedFile.created_at.desc()).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    category: str = Form("general"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings.ensure_storage_directories()
    orig_name = Path(file.filename or "upload.bin").name
    ext = Path(orig_name).suffix.lower()
    if ext not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported extension '{ext}'. Allowed: {', '.join(settings.allowed_extensions_list)}",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit")
    if not _verify_magic_bytes(ext, content):
        raise HTTPException(status_code=400, detail="File content does not match declared file extension")

    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = Path(settings.UPLOAD_DIR) / stored_name
    dest.write_bytes(content)

    sha = hashlib.sha256(content).hexdigest()
    detected_mime = mimetypes.guess_type(orig_name)[0] or file.content_type or "application/octet-stream"

    record = UploadedFile(
        original_filename=orig_name,
        stored_filename=stored_name,
        file_path=str(dest),
        file_size=len(content),
        mime_type=file.content_type or detected_mime,
        detected_mime_type=detected_mime,
        file_extension=ext,
        checksum_sha256=sha,
        category=category,
        processing_status="uploaded",
        uploaded_by=current_user.id,
    )
    db.add(record)
    db.flush()
    log_audit(db, actor=current_user, action="FILE_UPLOADED", entity_type="uploaded_file", entity_id=record.id, details={"filename": orig_name, "category": category})
    db.commit()
    db.refresh(record)
    return _serialize(record)


@router.get("/{file_id}/download")
def download_upload(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = db.query(UploadedFile).filter(UploadedFile.id == file_id, UploadedFile.is_deleted.is_(False)).first()
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")
    if current_user.role.name not in {"admin", "hod"} and rec.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    if not Path(rec.file_path).exists():
        raise HTTPException(status_code=404, detail="Stored file missing from disk")
    return FileResponse(path=rec.file_path, filename=rec.original_filename, media_type=rec.detected_mime_type or "application/octet-stream")


@router.delete("/{file_id}")
def delete_upload(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = db.query(UploadedFile).filter(UploadedFile.id == file_id, UploadedFile.is_deleted.is_(False)).first()
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")
    if current_user.role.name != "admin" and rec.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    rec.soft_delete()
    db.commit()
    return {"message": "File removed"}

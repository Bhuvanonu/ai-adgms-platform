"""AI syllabus extraction, verification, and correction routes."""

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, log_audit
from app.models.file_extraction import ExtractedData, UploadedFile
from app.models.user import User
from app.services.syllabus_parser import analyze_syllabus_file, is_tesseract_available

router = APIRouter(prefix="/syllabus", tags=["Syllabus Analysis"])


class VerifySyllabusRequest(BaseModel):
    corrected_json: Dict[str, Any]


def _serialize(e: ExtractedData) -> dict:
    return {
        "id": e.id,
        "file_id": e.file_id,
        "extraction_type": e.extraction_type,
        "extraction_method": e.extraction_method,
        "structured_json": e.structured_json,
        "corrected_json": e.corrected_json,
        "validation_warnings": e.validation_warnings or [],
        "confidence_score": e.confidence_score,
        "is_verified": e.is_verified,
        "raw_text": (e.raw_text or "")[:8000],
        "created_at": e.created_at.isoformat() if e.created_at else None,
    }


@router.get("/capabilities")
def ocr_capabilities():
    from app.services.pdf_service import find_libreoffice

    return {
        "tesseract_available": is_tesseract_available(),
        "libreoffice_available": bool(find_libreoffice()),
        "pdf_engine": "libreoffice" if find_libreoffice() else "reportlab_ubdtce_mirror",
    }


@router.get("")
def list_analyses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(ExtractedData)
        .filter(ExtractedData.extraction_type == "syllabus", ExtractedData.is_deleted.is_(False))
        .order_by(ExtractedData.created_at.desc())
        .all()
    )
    return [_serialize(r) for r in rows]


@router.post("/analyze/{file_id}")
def analyze_syllabus(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    uf = db.query(UploadedFile).filter(UploadedFile.id == file_id, UploadedFile.is_deleted.is_(False)).first()
    if not uf:
        raise HTTPException(status_code=404, detail="Uploaded file not found")

    uf.processing_status = "processing"
    db.commit()

    try:
        result = analyze_syllabus_file(uf.file_path)
    except Exception as exc:
        uf.processing_status = "failed"
        uf.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=422, detail=f"Syllabus extraction failed: {exc}")

    ext_rec = ExtractedData(
        file_id=uf.id,
        extraction_type="syllabus",
        extraction_method=result.pop("extraction_method", "rule_based"),
        raw_text=result.pop("raw_text", ""),
        structured_json=result,
        validation_warnings=[{"message": w} for w in result.get("warnings", [])],
        confidence_score=result.get("confidence_score", 0.0),
        is_verified=False,
    )
    uf.processing_status = "processed"
    db.add(ext_rec)
    db.flush()
    log_audit(db, actor=current_user, action="SYLLABUS_ANALYZED", entity_type="extracted_data", entity_id=ext_rec.id)
    db.commit()
    db.refresh(ext_rec)
    return _serialize(ext_rec)


@router.get("/{extraction_id}")
def get_analysis(
    extraction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = db.query(ExtractedData).filter(ExtractedData.id == extraction_id, ExtractedData.is_deleted.is_(False)).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Extraction record not found")
    return _serialize(rec)


@router.put("/{extraction_id}/verify")
def verify_analysis(
    extraction_id: int,
    payload: VerifySyllabusRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = db.query(ExtractedData).filter(ExtractedData.id == extraction_id, ExtractedData.is_deleted.is_(False)).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Extraction record not found")
    rec.corrected_json = payload.corrected_json
    rec.is_verified = True
    rec.verified_by = current_user.id
    rec.verified_at = datetime.now(timezone.utc)
    log_audit(db, actor=current_user, action="SYLLABUS_VERIFIED", entity_type="extracted_data", entity_id=rec.id)
    db.commit()
    db.refresh(rec)
    return _serialize(rec)

"""HOD Review, Approval Workflow, Comments, and Version Control routes."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.api.routes.course_files import course_file_to_dict
from app.core.database import get_db
from app.core.deps import get_current_user, log_audit, require_roles
from app.models.course_file import CourseFile
from app.models.document import DocumentVersion, GeneratedDocument
from app.models.user import User
from app.models.workflow import ApprovalLog, ReviewerComment
from app.services.validation_service import validate_course_file

router = APIRouter(prefix="/approvals", tags=["Approvals & Versions"])


class ActionRemarks(BaseModel):
    remarks: Optional[str] = ""


class CommentCreate(BaseModel):
    comment_text: str = Field(..., min_length=2)
    section_key: Optional[str] = None
    comment_type: str = "remark"


def _ensure_doc(db: Session, cf: CourseFile) -> GeneratedDocument:
    if cf.document_id:
        g = db.query(GeneratedDocument).filter(GeneratedDocument.id == cf.document_id).first()
        if g:
            return g
    g = GeneratedDocument(
        title=cf.title,
        document_type="course_file",
        template_id=cf.template_id,
        template_version_id=cf.template_version_id,
        created_by=cf.created_by,
        status=cf.status,
        current_version_number=cf.current_version,
        content_json=course_file_to_dict(cf),
    )
    db.add(g)
    db.flush()
    cf.document_id = g.id
    return g


@router.get("/queue")
def review_queue(
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("hod", "admin")),
):
    q = db.query(CourseFile).filter(CourseFile.is_deleted.is_(False))
    if status_filter:
        q = q.filter(CourseFile.status == status_filter.upper())
    rows = q.order_by(CourseFile.updated_at.desc()).all()
    return [
        {
            "id": cf.id,
            "document_id": cf.document_id,
            "title": cf.title,
            "faculty_name": cf.faculty_name,
            "subject_code": cf.subject_code,
            "subject_name": cf.subject_name,
            "semester": cf.semester,
            "section": cf.section,
            "academic_year": cf.academic_year,
            "status": cf.status,
            "validation_status": cf.validation_status,
            "current_version": cf.current_version,
            "is_locked": cf.is_locked,
            "updated_at": cf.updated_at.isoformat() if cf.updated_at else None,
        }
        for cf in rows
    ]


@router.post("/course-file/{cf_id}/submit")
def submit_course_file(
    cf_id: int,
    payload: ActionRemarks = ActionRemarks(),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    if user.role.name != "admin" and cf.created_by != user.id:
        raise HTTPException(status_code=403, detail="Only the owning faculty can submit")
    if cf.status not in {"DRAFT", "CHANGES_REQUESTED"}:
        raise HTTPException(status_code=409, detail=f"Cannot submit from status '{cf.status}'")

    val = validate_course_file(course_file_to_dict(cf))
    cf.validation_status = val["status"]
    if not val["can_submit"]:
        raise HTTPException(
            status_code=422,
            detail={"message": "Resolve critical validation errors before submission", "validation": val},
        )

    gdoc = _ensure_doc(db, cf)
    old_status = cf.status
    action = "RESUBMIT" if old_status == "CHANGES_REQUESTED" else "SUBMIT"
    cf.status = "SUBMITTED"
    gdoc.status = "SUBMITTED"
    gdoc.content_json = course_file_to_dict(cf)

    db.add(ApprovalLog(document_id=gdoc.id, version_number=cf.current_version, actor_id=user.id, action=action, from_status=old_status, to_status="SUBMITTED", remarks=payload.remarks))
    log_audit(db, actor=user, action=action, entity_type="course_file", entity_id=cf.id, details={"remarks": payload.remarks})
    db.commit()
    return {"id": cf.id, "status": cf.status, "validation": val}


@router.post("/course-file/{cf_id}/transition/{action}")
def hod_transition(
    cf_id: int,
    action: str,
    payload: ActionRemarks = ActionRemarks(),
    db: Session = Depends(get_db),
    reviewer: User = Depends(require_roles("hod", "admin")),
):
    action_u = action.upper()
    mapping = {
        "START_REVIEW": ("UNDER_REVIEW", False),
        "REQUEST_CHANGES": ("CHANGES_REQUESTED", False),
        "APPROVE": ("APPROVED", True),
        "REJECT": ("REJECTED", False),
    }
    if action_u not in mapping:
        raise HTTPException(status_code=400, detail="Action must be start_review, request_changes, approve, or reject")

    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    if action_u in {"REQUEST_CHANGES", "REJECT"} and not (payload.remarks or "").strip():
        raise HTTPException(status_code=400, detail="Remarks/reason are required when requesting changes or rejecting")

    gdoc = _ensure_doc(db, cf)
    old_status = cf.status
    new_status, should_lock = mapping[action_u]
    cf.status = new_status
    cf.is_locked = should_lock
    gdoc.status = new_status
    gdoc.is_locked = should_lock
    if should_lock:
        gdoc.approved_at = datetime.now(timezone.utc)
        gdoc.approved_by = reviewer.id

    db.add(ApprovalLog(document_id=gdoc.id, version_number=cf.current_version, actor_id=reviewer.id, action=action_u, from_status=old_status, to_status=new_status, remarks=payload.remarks))
    if payload.remarks:
        ctype = "rejection_reason" if action_u == "REJECT" else ("change_request" if action_u == "REQUEST_CHANGES" else "remark")
        db.add(ReviewerComment(document_id=gdoc.id, version_number=cf.current_version, author_id=reviewer.id, comment_text=payload.remarks, comment_type=ctype))
    log_audit(db, actor=reviewer, action=action_u, entity_type="course_file", entity_id=cf.id, details={"from": old_status, "to": new_status, "remarks": payload.remarks})
    db.commit()
    return {"id": cf.id, "status": cf.status, "is_locked": cf.is_locked}


@router.post("/course-file/{cf_id}/new-revision")
def create_new_revision(
    cf_id: int,
    payload: ActionRemarks = ActionRemarks(),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    if user.role.name != "admin" and cf.created_by != user.id:
        raise HTTPException(status_code=403, detail="Only owning faculty or admin can create a revision")

    gdoc = _ensure_doc(db, cf)
    old_status = cf.status
    cf.current_version += 1
    cf.status = "DRAFT"
    cf.is_locked = False
    gdoc.current_version_number = cf.current_version
    gdoc.status = "DRAFT"
    gdoc.is_locked = False
    snap = course_file_to_dict(cf)
    gdoc.content_json = snap
    db.add(DocumentVersion(document_id=gdoc.id, version_number=cf.current_version, content_snapshot=snap, status_at_version="DRAFT", change_summary=payload.remarks or f"Revision v{cf.current_version}", edited_by=user.id))
    db.add(ApprovalLog(document_id=gdoc.id, version_number=cf.current_version, actor_id=user.id, action="CREATE_REVISION", from_status=old_status, to_status="DRAFT", remarks=payload.remarks))
    db.commit()
    return {"id": cf.id, "current_version": cf.current_version, "status": cf.status}


@router.post("/course-file/{cf_id}/comments")
def add_comment(
    cf_id: int,
    payload: CommentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    gdoc = _ensure_doc(db, cf)
    c = ReviewerComment(
        document_id=gdoc.id,
        version_number=cf.current_version,
        author_id=user.id,
        section_key=payload.section_key,
        comment_text=payload.comment_text,
        comment_type=payload.comment_type if payload.comment_type in {"remark", "inline", "change_request", "rejection_reason"} else "remark",
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "comment_text": c.comment_text, "section_key": c.section_key, "comment_type": c.comment_type}


@router.get("/course-file/{cf_id}/history")
def get_history(
    cf_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cf = db.query(CourseFile).filter(CourseFile.id == cf_id, CourseFile.is_deleted.is_(False)).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Course file not found")
    if not cf.document_id:
        return {"logs": [], "comments": [], "versions": []}
    logs = (
        db.query(ApprovalLog)
        .options(joinedload(ApprovalLog.actor))
        .filter(ApprovalLog.document_id == cf.document_id)
        .order_by(ApprovalLog.created_at.desc())
        .all()
    )
    comments = (
        db.query(ReviewerComment)
        .options(joinedload(ReviewerComment.author))
        .filter(ReviewerComment.document_id == cf.document_id, ReviewerComment.is_deleted.is_(False))
        .order_by(ReviewerComment.created_at.desc())
        .all()
    )
    versions = (
        db.query(DocumentVersion)
        .options(joinedload(DocumentVersion.editor))
        .filter(DocumentVersion.document_id == cf.document_id)
        .order_by(DocumentVersion.version_number.desc())
        .all()
    )
    return {
        "logs": [
            {
                "id": l.id,
                "action": l.action,
                "from_status": l.from_status,
                "to_status": l.to_status,
                "version_number": l.version_number,
                "remarks": l.remarks,
                "actor_name": l.actor.full_name if l.actor else "System",
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ],
        "comments": [
            {
                "id": c.id,
                "comment_text": c.comment_text,
                "section_key": c.section_key,
                "comment_type": c.comment_type,
                "is_resolved": c.is_resolved,
                "author_name": c.author.full_name if c.author else "Reviewer",
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in comments
        ],
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "status_at_version": v.status_at_version,
                "change_summary": v.change_summary,
                "editor_name": v.editor.full_name if v.editor else "System",
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ],
    }

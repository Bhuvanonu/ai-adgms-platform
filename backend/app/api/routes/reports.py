"""Real database-backed analytics, dashboard statistics, audit logs, and system settings."""

from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.academic import AcademicCalendar
from app.models.course_file import AuditLog, CourseFile, Department
from app.models.file_extraction import UploadedFile
from app.models.settings import SystemSetting
from app.models.template import Template
from app.models.user import User

router = APIRouter(prefix="/reports", tags=["Reports & Settings"])


class SettingUpdate(BaseModel):
    value: str


@router.get("/dashboard")
def dashboard_stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cf_q = db.query(CourseFile).filter(CourseFile.is_deleted.is_(False))
    if user.role.name == "faculty":
        cf_q = cf_q.filter(CourseFile.created_by == user.id)

    status_counts: Dict[str, int] = {}
    for row in cf_q.with_entities(CourseFile.status, func.count(CourseFile.id)).group_by(CourseFile.status).all():
        status_counts[row[0]] = row[1]

    return {
        "total_course_files": sum(status_counts.values()),
        "status_breakdown": status_counts,
        "draft": status_counts.get("DRAFT", 0),
        "submitted": status_counts.get("SUBMITTED", 0),
        "under_review": status_counts.get("UNDER_REVIEW", 0),
        "changes_requested": status_counts.get("CHANGES_REQUESTED", 0),
        "approved": status_counts.get("APPROVED", 0),
        "rejected": status_counts.get("REJECTED", 0),
        "total_users": db.query(User).filter(User.is_deleted.is_(False)).count() if user.role.name in {"admin", "hod"} else None,
        "total_templates": db.query(Template).filter(Template.is_deleted.is_(False)).count(),
        "total_uploads": db.query(UploadedFile).filter(UploadedFile.is_deleted.is_(False)).count(),
        "total_calendars": db.query(AcademicCalendar).filter(AcademicCalendar.is_deleted.is_(False)).count(),
    }


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin", "hod")),
):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "actor_email": r.actor_email,
            "actor_role": r.actor_role,
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "details": r.details,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(SystemSetting).order_by(SystemSetting.category, SystemSetting.key).all()
    if user.role.name != "admin":
        rows = [r for r in rows if r.is_public]
    dept = db.query(Department).filter(Department.code == "MCA").first()
    return {
        "settings": [
            {
                "key": r.key,
                "value": r.value,
                "category": r.category,
                "description": r.description,
                "is_public": r.is_public,
            }
            for r in rows
        ],
        "department": {
            "code": dept.code,
            "name": dept.name,
            "vision": dept.vision,
            "mission": dept.mission,
            "peos": dept.peos,
            "psos": dept.psos,
            "pos": dept.pos,
        }
        if dept
        else None,
    }


@router.put("/settings/{key}")
def update_setting(
    key: str,
    payload: SettingUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    s = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not s:
        raise HTTPException(status_code=404, detail="Setting not found")
    s.value = payload.value
    s.updated_by = admin.id
    db.commit()
    return {"key": s.key, "value": s.value}

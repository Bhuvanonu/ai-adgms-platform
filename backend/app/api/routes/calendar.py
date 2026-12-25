"""Academic calendars and institutional holidays management routes."""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.deps import get_current_user, log_audit, require_roles
from app.models.academic import AcademicCalendar, Holiday
from app.models.user import User

router = APIRouter(prefix="/calendar", tags=["Academic Calendar"])


class HolidayCreate(BaseModel):
    holiday_date: date
    name: str = Field(..., min_length=2, max_length=200)
    holiday_type: str = "institutional"
    description: Optional[str] = None


class CalendarCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    academic_year: str
    semester: str
    department: Optional[str] = "MCA"
    start_date: date
    end_date: date
    working_days: List[str] = Field(
        default_factory=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    )


def _serialize(cal: AcademicCalendar) -> dict:
    return {
        "id": cal.id,
        "title": cal.title,
        "academic_year": cal.academic_year,
        "semester": cal.semester,
        "department": cal.department,
        "start_date": cal.start_date.isoformat(),
        "end_date": cal.end_date.isoformat(),
        "working_days": cal.working_days or [],
        "is_active": cal.is_active,
        "holidays": [
            {
                "id": h.id,
                "holiday_date": h.holiday_date.isoformat(),
                "name": h.name,
                "holiday_type": h.holiday_type,
                "description": h.description,
            }
            for h in (cal.holidays or [])
        ],
    }


@router.get("")
def list_calendars(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = (
        db.query(AcademicCalendar)
        .options(joinedload(AcademicCalendar.holidays))
        .filter(AcademicCalendar.is_deleted.is_(False))
        .order_by(AcademicCalendar.created_at.desc())
        .all()
    )
    return [_serialize(c) for c in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_calendar(
    payload: CalendarCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="end_date must be >= start_date")
    cal = AcademicCalendar(
        title=payload.title,
        academic_year=payload.academic_year,
        semester=payload.semester,
        department=payload.department,
        start_date=payload.start_date,
        end_date=payload.end_date,
        working_days=payload.working_days,
        created_by=admin.id,
    )
    db.add(cal)
    db.flush()
    log_audit(db, actor=admin, action="CALENDAR_CREATED", entity_type="academic_calendar", entity_id=cal.id)
    db.commit()
    db.refresh(cal)
    return _serialize(cal)


@router.post("/{calendar_id}/holidays", status_code=status.HTTP_201_CREATED)
def add_holiday(
    calendar_id: int,
    payload: HolidayCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    cal = db.query(AcademicCalendar).filter(AcademicCalendar.id == calendar_id, AcademicCalendar.is_deleted.is_(False)).first()
    if not cal:
        raise HTTPException(status_code=404, detail="Calendar not found")
    if payload.holiday_type not in {"public", "institutional", "exam", "vacation"}:
        raise HTTPException(status_code=400, detail="Invalid holiday_type")
    if db.query(Holiday).filter(Holiday.calendar_id == calendar_id, Holiday.holiday_date == payload.holiday_date).first():
        raise HTTPException(status_code=409, detail="Holiday already exists on that date")
    h = Holiday(
        calendar_id=calendar_id,
        holiday_date=payload.holiday_date,
        name=payload.name,
        holiday_type=payload.holiday_type,
        description=payload.description,
    )
    db.add(h)
    db.commit()
    db.refresh(h)
    return {
        "id": h.id,
        "holiday_date": h.holiday_date.isoformat(),
        "name": h.name,
        "holiday_type": h.holiday_type,
        "description": h.description,
    }


@router.delete("/holidays/{holiday_id}")
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    h = db.query(Holiday).filter(Holiday.id == holiday_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Holiday not found")
    db.delete(h)
    db.commit()
    return {"message": "Holiday removed"}

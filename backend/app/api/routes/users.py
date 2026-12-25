"""Admin user & faculty management routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.deps import log_audit, require_roles
from app.core.security import hash_password
from app.models.academic import FacultyDetail
from app.models.user import Role, User

router = APIRouter(prefix="/users", tags=["Users"])


class UserCreate(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = "faculty"
    department: Optional[str] = "MCA"
    employee_id: Optional[str] = None
    designation: Optional[str] = "Assistant Professor"
    phone: Optional[str] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    department: Optional[str] = None
    employee_id: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6)


def _out(u: User) -> dict:
    return {
        "id": u.id,
        "email": u.email,
        "username": u.username,
        "full_name": u.full_name,
        "role": u.role.name if u.role else "",
        "department": u.department,
        "employee_id": u.employee_id,
        "phone": u.phone,
        "is_active": u.is_active,
        "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


@router.get("")
def list_users(
    role: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin", "hod")),
):
    q = db.query(User).options(joinedload(User.role)).filter(User.is_deleted.is_(False))
    if role:
        q = q.join(Role).filter(Role.name == role.lower())
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((User.full_name.ilike(like)) | (User.email.ilike(like)) | (User.username.ilike(like)))
    return [_out(u) for u in q.order_by(User.created_at.desc()).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    email_n = payload.email.strip().lower()
    if db.query(User).filter((User.email == email_n) | (User.username == payload.username.strip())).first():
        raise HTTPException(status_code=409, detail="Email or username already exists")
    role = db.query(Role).filter(Role.name == payload.role.lower()).first()
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role")

    user = User(
        email=email_n,
        username=payload.username.strip(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=role.id,
        department=payload.department or "MCA",
        employee_id=payload.employee_id,
        phone=payload.phone,
        is_active=True,
    )
    db.add(user)
    db.flush()

    if role.name == "faculty":
        emp_code = payload.employee_id or f"FAC{user.id:03d}"
        db.add(
            FacultyDetail(
                user_id=user.id,
                employee_code=emp_code,
                name=user.full_name,
                email=user.email,
                designation=payload.designation or "Assistant Professor",
                department=user.department or "MCA",
                phone=user.phone,
            )
        )

    log_audit(db, actor=admin, action="USER_CREATED", entity_type="user", entity_id=user.id, details={"email": user.email, "role": role.name})
    db.commit()
    db.refresh(user)
    user.role = role
    return _out(user)


@router.patch("/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id, User.is_deleted.is_(False)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.department is not None:
        user.department = payload.department
    if payload.employee_id is not None:
        user.employee_id = payload.employee_id
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password:
        user.password_hash = hash_password(payload.password)
    if payload.role:
        r = db.query(Role).filter(Role.name == payload.role.lower()).first()
        if not r:
            raise HTTPException(status_code=400, detail="Invalid role")
        user.role_id = r.id
        user.role = r

    log_audit(db, actor=admin, action="USER_UPDATED", entity_type="user", entity_id=user.id)
    db.commit()
    db.refresh(user)
    return _out(user)


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own active admin account")
    user = db.query(User).filter(User.id == user_id, User.is_deleted.is_(False)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.soft_delete()
    user.is_active = False
    log_audit(db, actor=admin, action="USER_DELETED", entity_type="user", entity_id=user.id)
    db.commit()
    return {"message": "User deactivated and soft-deleted"}

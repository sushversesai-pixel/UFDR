from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..deps import get_current_user, require_role
from ..security import hash_password, validate_password_strength
from ..services.audit_service import append_event

router = APIRouter()


class CreateUserRequest(BaseModel):
    email: str
    password: str
    full_name: str = ""
    role: str = "investigator"


class UpdateUserRequest(BaseModel):
    role: str | None = None
    is_active: bool | None = None
    full_name: str | None = None
    password: str | None = None


def _out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role,
            "is_active": u.is_active, "created_at": u.created_at.isoformat()}


@router.get("/users")
def list_users(user=Depends(require_role("admin")), db: Session = Depends(get_db)):
    return [_out(u) for u in db.query(User).order_by(User.id).all()]


@router.post("/users")
def create_user(req: CreateUserRequest, user=Depends(require_role("admin")), db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    if "@" not in email:
        raise HTTPException(400, "Invalid email address")
    if req.role not in ("admin", "investigator", "analyst", "visitor"):
        raise HTTPException(400, "Invalid role")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(400, "Email already registered")
    problems = validate_password_strength(req.password)
    if problems:
        raise HTTPException(400, " ".join(problems))
    u = User(email=email, hashed_password=hash_password(req.password), full_name=req.full_name[:255], role=req.role)
    db.add(u)
    db.commit()
    db.refresh(u)
    append_event(db, "user_created", actor_id=user.id, target_type="user", target_id=u.id, details={"role": u.role})
    return _out(u)


@router.put("/users/{user_id}")
def update_user(user_id: int, req: UpdateUserRequest, user=Depends(require_role("admin")), db: Session = Depends(get_db)):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(404, "User not found")
    if target.id == user.id and req.is_active is False:
        raise HTTPException(400, "You cannot disable your own account")
    if req.role is not None:
        if req.role not in ("admin", "investigator", "analyst", "visitor"):
            raise HTTPException(400, "Invalid role")
        if target.role == "admin" and req.role != "admin":
            other_admins = db.query(User).filter(User.role == "admin", User.is_active.is_(True), User.id != target.id).count()
            if other_admins == 0:
                raise HTTPException(400, "At least one active administrator must remain")
        target.role = req.role
    if req.is_active is not None:
        if target.role == "admin" and not req.is_active:
            other_admins = db.query(User).filter(User.role == "admin", User.is_active.is_(True), User.id != target.id).count()
            if other_admins == 0:
                raise HTTPException(400, "At least one active administrator must remain")
        target.is_active = req.is_active
    if req.full_name is not None:
        target.full_name = req.full_name[:255]
    if req.password is not None:
        problems = validate_password_strength(req.password)
        if problems:
            raise HTTPException(400, " ".join(problems))
        target.hashed_password = hash_password(req.password)
    db.commit()
    db.refresh(target)
    append_event(db, "user_updated", actor_id=user.id, target_type="user", target_id=target.id,
                 details={"role": target.role, "is_active": target.is_active, "password_changed": req.password is not None})
    return _out(target)


@router.get("/users/me")
def me(user=Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}

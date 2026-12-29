from __future__ import annotations

import re
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..security import hash_password, verify_password, create_access_token, validate_password_strength
from ..deps import get_current_user, require_write_access
from ..config import get_settings

router = APIRouter()
settings = get_settings()

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Per-email failed-login throttling (complements the IP rate limiter in main.py).
_failed: dict[str, deque] = defaultdict(deque)


def _login_throttled(email: str) -> bool:
    q = _failed[email.lower()]
    now = time.time()
    while q and q[0] < now - 300:
        q.popleft()
    return len(q) >= 8


def _record_failure(email: str) -> None:
    _failed[email.lower()].append(time.time())


class RegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str = ""
    role: str = "investigator"


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


def _user_out(user: User) -> dict:
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}


@router.get("/auth/config")
def auth_config():
    """Public, non-sensitive client configuration."""
    return {
        "allow_self_registration": settings.allow_self_registration,
        "demo_mode": settings.demo_mode,
        "environment": settings.environment,
    }


@router.post("/auth/register")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    if not settings.allow_self_registration:
        raise HTTPException(status_code=403, detail="Self-registration is disabled. Contact an administrator.")
    email = req.email.strip().lower()
    if not _EMAIL_RE.match(email) or len(email) > 254:
        raise HTTPException(status_code=400, detail="Invalid email address")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    problems = validate_password_strength(req.password)
    if problems:
        raise HTTPException(status_code=400, detail=" ".join(problems))
    role = req.role if req.role in ("investigator", "analyst") else "investigator"
    user = User(email=email, hashed_password=hash_password(req.password), full_name=req.full_name[:255], role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(str(user.id), user.role)
    return {"access_token": token, "token_type": "bearer", "user": _user_out(user)}


@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    email = (form.username or "").strip().lower()
    if _login_throttled(email):
        raise HTTPException(status_code=429, detail="Too many failed attempts. Try again later.")
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(form.password, user.hashed_password):
        _record_failure(email)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")
    token = create_access_token(str(user.id), user.role)
    return {"access_token": token, "token_type": "bearer", "user": _user_out(user)}


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)):
    return _user_out(user)


@router.post("/auth/change-password")
def change_password(req: ChangePasswordRequest, user: User = Depends(require_write_access), db: Session = Depends(get_db)):
    if not verify_password(req.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    problems = validate_password_strength(req.new_password)
    if problems:
        raise HTTPException(status_code=400, detail=" ".join(problems))
    if req.current_password == req.new_password:
        raise HTTPException(status_code=400, detail="New password must differ from current password")
    user.hashed_password = hash_password(req.new_password)
    db.commit()
    return {"changed": True}

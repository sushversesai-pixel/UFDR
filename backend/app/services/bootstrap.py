"""Bootstrap: create first administrator if none exists."""
from __future__ import annotations

import os

from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import SessionLocal
from ..models import User
from ..security import hash_password

settings = get_settings()


def ensure_first_admin() -> None:
    db: Session = SessionLocal()
    try:
        if db.query(User).count() > 0:
            return
        email = os.getenv("UFDR_ADMIN_EMAIL", "admin@ufdr.local")
        password = os.getenv("UFDR_ADMIN_PASSWORD", "ChangeMe!2026")
        name = os.getenv("UFDR_ADMIN_NAME", "Administrator")
        user = User(email=email, hashed_password=hash_password(password), full_name=name, role="admin")
        db.add(user)
        db.commit()
    finally:
        db.close()

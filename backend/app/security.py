"""Security helpers: password hashing, JWT tokens, RBAC."""
from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from .config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
settings = get_settings()

# Ensure a stable secret exists for local dev without committing one.
if not settings.jwt_secret:
    secret_file = settings.data_dir / ".jwt_secret"
    if secret_file.exists():
        settings.jwt_secret = secret_file.read_text().strip()
    else:
        settings.jwt_secret = secrets.token_urlsafe(48)
        secret_file.write_text(settings.jwt_secret)
        try:
            secret_file.chmod(0o600)
        except OSError:
            pass


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(plain, hashed)
    except Exception:
        return False


def create_access_token(subject: str, role: str, extra: Optional[dict] = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_minutes)).timestamp()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None


ROLE_RANK = {"analyst": 1, "investigator": 2, "admin": 3}


def has_role(user_role: str, required: str) -> bool:
    return ROLE_RANK.get(user_role, 0) >= ROLE_RANK.get(required, 99)

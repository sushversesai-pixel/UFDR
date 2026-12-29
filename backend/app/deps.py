"""FastAPI dependencies: current user, DB session, case authorization."""
from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import User, Case
from .security import decode_token

settings = get_settings()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    payload = decode_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    # The role is re-read from the database so role changes take effect immediately.
    return user


def require_role(required: str):
    def _check(user: User = Depends(get_current_user)):
        from .security import has_role
        if not has_role(user.role, required):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user
    return _check


def require_write_access(user: User = Depends(get_current_user)) -> User:
    """Block all mutating operations for read-only visitor accounts."""
    if user.role == "visitor" or not (user.role in {"admin", "investigator", "analyst"}):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Read-only account: this action is not permitted")
    return user


def get_case_or_404(case_id: str, user: User, db: Session) -> Case:
    case = db.query(Case).filter(Case.case_id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    # Admins can access all cases. Everyone else (including visitors) only owns cases.
    if user.role != "admin" and case.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Access to this case is denied")
    return case


def case_access(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Case:
    return get_case_or_404(case_id, user, db)

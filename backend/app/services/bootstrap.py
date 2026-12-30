"""Bootstrap: first administrator and public-demo visitor initialization.

No default password is shipped. In local mode, when UFDR_ADMIN_PASSWORD is not
set, a random password is generated and written to
`<data_dir>/initial_admin_credentials.txt` for the operator to read once.
In production/public/demo modes the password MUST be supplied via environment.
"""
from __future__ import annotations

import os
import stat

from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import SessionLocal
from ..models import User, Case
from ..security import hash_password, validate_password_strength

settings = get_settings()

CREDENTIALS_FILE = settings.data_dir / "initial_admin_credentials.txt"


def _write_credentials(role: str, email: str, password: str) -> None:
    lines = [
        "UFDR Sentinel initial credentials (DELETE THIS FILE AFTER FIRST LOGIN)",
        f"role={role}",
        f"email={email}",
        f"password={password}",
        "",
        "Change the password after login. Do not commit this file.",
    ]
    CREDENTIALS_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(CREDENTIALS_FILE, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def ensure_first_admin() -> None:
    db: Session = SessionLocal()
    try:
        if db.query(User).filter(User.role == "admin").count() > 0:
            return
        email = settings.admin_email or "admin@ufdr.local"
        password = settings.admin_password
        generated = False
        if not password:
            if settings.is_public:
                raise RuntimeError(
                    "UFDR_ADMIN_PASSWORD must be set before first start in production/public/demo mode."
                )
            import secrets
            password = "Aa1!" + secrets.token_urlsafe(15)
            generated = True
        problems = validate_password_strength(password)
        if problems:
            raise RuntimeError("UFDR_ADMIN_PASSWORD does not meet policy: " + "; ".join(problems))
        user = User(email=email.lower(), hashed_password=hash_password(password), full_name=settings.admin_name, role="admin")
        db.add(user)
        db.commit()
        if generated:
            _write_credentials("admin", email, password)
            print(f"[UFDR] Generated initial admin credentials for {email}. See {CREDENTIALS_FILE}")
    finally:
        db.close()


def ensure_demo_visitor() -> User | None:
    """In demo mode, ensure a read-only visitor account with a synthetic case."""
    if not settings.demo_mode:
        return None
    from .synthetic_data import generate_case

    db: Session = SessionLocal()
    try:
        visitor = db.query(User).filter(User.email == settings.visitor_email.lower()).first()
        generated = False
        password = settings.visitor_password
        if visitor is None:
            if not password:
                if settings.is_public:
                    raise RuntimeError(
                        "UFDR_VISITOR_PASSWORD must be set when UFDR_DEMO_MODE is enabled in public mode."
                    )
                import secrets
                password = "Aa1!" + secrets.token_urlsafe(15)
                generated = True
            problems = validate_password_strength(password)
            if problems:
                raise RuntimeError("UFDR_VISITOR_PASSWORD does not meet policy: " + "; ".join(problems))
            visitor = User(
                email=settings.visitor_email.lower(),
                hashed_password=hash_password(password),
                full_name="Read-Only Visitor",
                role="visitor",
                is_active=True,
            )
            db.add(visitor)
            db.commit()
            db.refresh(visitor)
            if generated:
                _write_credentials("visitor", visitor.email, password)
        # Ensure the visitor owns a synthetic demonstration case.
        has_case = db.query(Case).filter(Case.owner_id == visitor.id).first()
        if not has_case:
            generate_case(db, visitor, size="small", seed=42, case_id="PUBLIC-DEMO", title="Public Synthetic Demo Case")
        return visitor
    finally:
        db.close()

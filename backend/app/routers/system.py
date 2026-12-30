from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user, require_role
from ..models import Case, Evidence, EvidenceRecord, Anomaly, Report, AuditEvent, User
from ..services.search_service import ai_mode
from ..services.audit_service import verify_chain

settings = get_settings()
router = APIRouter()


def _dir_size(path) -> int:
    total = 0
    try:
        for p in path.rglob("*"):
            if p.is_file():
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
    except OSError:
        pass
    return total


@router.get("/dashboard/stats")
def dashboard_stats(user=Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == "admin":
        cases = db.query(Case).all()
    else:
        cases = db.query(Case).filter(Case.owner_id == user.id).all()
    ids = [c.id for c in cases]
    pending = db.query(Anomaly).filter(Anomaly.case_id.in_(ids), Anomaly.review_status == "pending").count() if ids else 0
    confirmed = db.query(Anomaly).filter(Anomaly.case_id.in_(ids), Anomaly.review_status == "confirmed").count() if ids else 0
    return {
        "case_count": len(cases),
        "active_case_count": len([c for c in cases if not c.archived]),
        "evidence_count": sum(len(c.evidence) for c in cases),
        "record_count": sum(len(c.records) for c in cases),
        "pending_anomalies": pending,
        "confirmed_anomalies": confirmed,
    }


@router.get("/system/status")
def system_status(user=Depends(require_role("admin")), db: Session = Depends(get_db)):
    chain = verify_chain(db)
    db_kind = "sqlite" if settings.resolved_database_url.startswith("sqlite") else "external"
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "ai_mode": ai_mode(),
        "lightweight_mode": settings.lightweight_mode,
        "demo_mode": settings.demo_mode,
        "allow_self_registration": settings.allow_self_registration,
        "encryption_at_rest": settings.encrypt_evidence_at_rest,
        "database_kind": db_kind,
        "counts": {
            "users": db.query(User).count(),
            "cases": db.query(Case).count(),
            "evidence": db.query(Evidence).count(),
            "records": db.query(EvidenceRecord).count(),
            "reports": db.query(Report).count(),
            "audit_events": db.query(AuditEvent).count(),
        },
        "storage_bytes": {
            "data": _dir_size(settings.data_dir),
            "uploads": _dir_size(settings.upload_dir),
            "vector_index": _dir_size(settings.vector_dir),
        },
        "limits": {
            "max_upload_bytes": settings.max_upload_bytes,
            "max_extracted_bytes": settings.max_extracted_bytes,
            "max_archive_entries": settings.max_archive_entries,
            "max_compression_ratio": settings.max_compression_ratio,
            "max_records_per_file": settings.max_records_per_file,
            "rate_limit_per_minute": settings.rate_limit_per_minute,
            "login_rate_limit_per_minute": settings.login_rate_limit_per_minute,
        },
        "audit_chain": {"valid": chain["valid"], "event_count": chain["event_count"], "broken_event_ids": chain["broken_event_ids"]},
        "security_notes": [
            "Local hash-linked audit logs can be altered by a privileged actor with database access.",
            "Evidence encryption at rest is optional and configured by the operator.",
            "In-memory rate limits apply per process, not across multiple workers.",
        ],
    }

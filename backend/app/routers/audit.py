from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_role, get_case_or_404
from ..models import AuditEvent, Case
from ..services.audit_service import verify_chain

router = APIRouter()


@router.get("/cases/{case_id}/audit")
def case_audit(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_or_404(case_id, user, db)
    events = db.query(AuditEvent).filter(AuditEvent.case_id == case.id).order_by(AuditEvent.id.asc()).all()
    return [{"id": e.id, "event_type": e.event_type, "actor_id": e.actor_id, "target_type": e.target_type,
             "target_id": e.target_id, "timestamp": e.timestamp.isoformat(),
             "details": json.loads(e.details_json or "{}"),
             "prev_hash": e.prev_hash, "event_hash": e.event_hash} for e in events]


@router.get("/audit/verify")
def verify(user=Depends(get_current_user), db: Session = Depends(get_db)):
    return verify_chain(db)


@router.get("/audit/recent")
def recent(user=Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(AuditEvent)
    if user.role != "admin":
        owned_ids = [c.id for c in db.query(Case).filter(Case.owner_id == user.id).all()]
        # Only show events tied to the caller's cases or global events they caused.
        q = q.filter((AuditEvent.case_id.in_(owned_ids)) | ((AuditEvent.case_id.is_(None)) & (AuditEvent.actor_id == user.id)))
    events = q.order_by(AuditEvent.id.desc()).limit(50).all()
    return [{"id": e.id, "case_id": e.case_id, "event_type": e.event_type, "actor_id": e.actor_id,
             "target_type": e.target_type, "target_id": e.target_id,
             "timestamp": e.timestamp.isoformat(), "details": json.loads(e.details_json or "{}")} for e in events]

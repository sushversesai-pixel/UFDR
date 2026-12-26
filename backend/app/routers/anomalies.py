from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Anomaly, EvidenceRecord
from ..services.anomaly_service import detect_anomalies

router = APIRouter()


@router.get("/cases/{case_id}/anomalies")
def list_anomalies(case_id: str, status: str | None = None, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    q = db.query(Anomaly).filter(Anomaly.case_id == case.id)
    if status:
        q = q.filter(Anomaly.review_status == status)
    items = q.order_by(Anomaly.created_at.desc()).all()
    out = []
    for a in items:
        out.append({
            "id": a.id,
            "anomaly_type": a.anomaly_type,
            "record_ids": __import__("json").loads(a.record_ids_json or "[]"),
            "evidence_ids": __import__("json").loads(a.evidence_ids_json or "[]"),
            "observed_value": a.observed_value,
            "baseline": a.baseline,
            "method": a.method,
            "score": a.score,
            "explanation": a.explanation,
            "limitations": a.limitations,
            "review_status": a.review_status,
            "created_at": a.created_at.isoformat(),
        })
    return out


@router.post("/cases/{case_id}/anomalies/detect")
def run_detection(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    created = detect_anomalies(db, case.id, user.id)
    return {"created": len(created), "ids": [a.id for a in created]}


@router.put("/cases/{case_id}/anomalies/{anomaly_id}/review")
def review_anomaly(case_id: str, anomaly_id: int, status: str = Query(...), user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    a = db.query(Anomaly).filter(Anomaly.id == anomaly_id, Anomaly.case_id == case.id).first()
    if not a:
        raise __import__("fastapi").HTTPException(404, "Anomaly not found")
    if status not in ("pending", "reviewed", "dismissed", "confirmed"):
        raise __import__("fastapi").HTTPException(400, "Invalid status")
    a.review_status = status
    a.reviewer_id = user.id
    db.commit()
    from ..services.audit_service import append_event
    append_event(db, "anomaly_reviewed", case_id=case.id, actor_id=user.id, target_type="anomaly", target_id=a.id, details={"status": status})
    return {"id": a.id, "review_status": a.review_status}

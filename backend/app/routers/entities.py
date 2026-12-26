from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Entity, EntityRecordLink, EvidenceRecord

router = APIRouter()


@router.get("/cases/{case_id}/entities")
def list_entities(case_id: str, entity_type: str | None = None, q: str | None = None,
                  user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    query = db.query(Entity).filter(Entity.case_id == case.id)
    if entity_type:
        query = query.filter(Entity.entity_type == entity_type)
    if q:
        query = query.filter(Entity.normalized_value.ilike(f"%{q.lower()}%"))
    ents = query.order_by(Entity.frequency.desc()).all()
    out = []
    for e in ents:
        rec_ids = [l.record_id for l in e.links]
        out.append({
            "id": e.id,
            "entity_type": e.entity_type,
            "value": e.value,
            "normalized_value": e.normalized_value,
            "frequency": e.frequency,
            "first_seen": e.first_seen.isoformat() if e.first_seen else None,
            "last_seen": e.last_seen.isoformat() if e.last_seen else None,
            "record_ids": rec_ids,
        })
    return out


@router.get("/cases/{case_id}/entities/{entity_id}/records")
def entity_records(case_id: str, entity_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    ent = db.query(Entity).filter(Entity.id == entity_id, Entity.case_id == case.id).first()
    if not ent:
        return []
    recs = db.query(EvidenceRecord).filter(EvidenceRecord.id.in_([l.record_id for l in ent.links])).all()
    return [{"id": r.id, "content": r.content, "timestamp_utc": r.timestamp_utc.isoformat() if r.timestamp_utc else None} for r in recs]

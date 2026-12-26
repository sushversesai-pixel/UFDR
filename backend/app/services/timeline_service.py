"""Timeline construction from evidence records."""
from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import EvidenceRecord


def build_timeline(db: Session, case_id: int, date_from=None, date_to=None,
                   record_types=None, device_id=None, search=None) -> dict:
    q = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id)
    if record_types:
        q = q.filter(EvidenceRecord.record_type.in_(record_types))
    if search:
        kw = f"%{search}%"
        from sqlalchemy import or_
        q = q.filter(or_(EvidenceRecord.content.ilike(kw), EvidenceRecord.sender.ilike(kw), EvidenceRecord.recipient.ilike(kw)))
    rows = q.all()
    events = []
    for r in rows:
        if r.timestamp_utc is None:
            continue
        if date_from:
            try:
                dt = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
                if r.timestamp_utc < dt:
                    continue
            except Exception:
                pass
        if date_to:
            try:
                dt = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
                if r.timestamp_utc > dt:
                    continue
            except Exception:
                pass
        loc = {}
        try:
            loc = json.loads(r.location_json or "{}")
        except Exception:
            pass
        events.append({
            "id": r.id,
            "evidence_id": r.evidence_id,
            "record_type": r.record_type,
            "source": r.source,
            "sender": r.sender,
            "recipient": r.recipient,
            "content": r.content,
            "timestamp_utc": r.timestamp_utc.isoformat(),
            "timestamp_original": r.timestamp_original,
            "timezone": r.timezone,
            "timestamp_status": "verified" if r.timestamp_utc else "uncertain",
            "location": loc,
            "entities": json.loads(r.entities_json or "[]"),
            "source_locator": r.source_locator,
        })
    events.sort(key=lambda e: e["timestamp_utc"])
    return {"total": len(events), "events": events}

"""Timeline construction from evidence records."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..models import EvidenceRecord, Evidence


def _parse_dt(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def timestamp_status(r: EvidenceRecord) -> str:
    if r.timestamp_utc is None:
        return "unparsed"
    if r.timezone:
        return "verified_timezone"
    return "assumed_utc"


def build_timeline(db: Session, case_id: int, date_from=None, date_to=None,
                   record_types=None, device_id=None, search=None) -> dict:
    q = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id)
    if record_types:
        q = q.filter(EvidenceRecord.record_type.in_(record_types))
    if device_id is not None:
        ev_ids = [e.id for e in db.query(Evidence).filter(Evidence.case_id == case_id, Evidence.device_id == device_id).all()]
        q = q.filter(EvidenceRecord.evidence_id.in_(ev_ids)) if ev_ids else q.filter(False)
    if search:
        kw = f"%{search}%"
        q = q.filter(or_(EvidenceRecord.content.ilike(kw), EvidenceRecord.sender.ilike(kw), EvidenceRecord.recipient.ilike(kw)))
    dt_from = _parse_dt(date_from)
    dt_to = _parse_dt(date_to)
    if dt_from:
        q = q.filter(EvidenceRecord.timestamp_utc >= dt_from)
    if dt_to:
        q = q.filter(EvidenceRecord.timestamp_utc <= dt_to)
    rows = q.all()
    events = []
    unparsed = 0
    for r in rows:
        if r.timestamp_utc is None:
            unparsed += 1
            continue
        try:
            loc = json.loads(r.location_json or "{}")
        except Exception:
            loc = {}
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
            "timestamp_status": timestamp_status(r),
            "location": loc,
            "entities": json.loads(r.entities_json or "[]"),
            "source_locator": r.source_locator,
        })
    events.sort(key=lambda e: (e["timestamp_utc"], e["id"]))
    return {"total": len(events), "unparsed_timestamp_count": unparsed, "events": events,
            "note": "Timestamps without source timezone are treated as UTC for ordering and marked assumed_utc."}

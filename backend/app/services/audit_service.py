"""Audit chain service: append-only, hash-linked custody events."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..models import AuditEvent


def _serialize(event_type: str, timestamp: str, actor_id, details: dict) -> str:
    return json.dumps(
        {"event_type": event_type, "timestamp": timestamp, "actor_id": actor_id, "details": details},
        sort_keys=True, separators=(",", ":"),
    )


def append_event(
    db: Session,
    event_type: str,
    case_id: int | None = None,
    actor_id: int | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    details: dict | None = None,
) -> AuditEvent:
    details = details or {}
    last = db.query(AuditEvent).order_by(AuditEvent.id.desc()).first()
    prev_hash = last.event_hash if last else "GENESIS"
    ts = datetime.now(timezone.utc)
    payload = _serialize(event_type, ts.isoformat(), actor_id, details)
    event_hash = hashlib.sha256((prev_hash + payload).encode("utf-8")).hexdigest()
    ev = AuditEvent(
        case_id=case_id,
        event_type=event_type,
        actor_id=actor_id,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        timestamp=ts,
        details_json=json.dumps(details, sort_keys=True),
        prev_hash=prev_hash,
        event_hash=event_hash,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


def verify_chain(db: Session) -> dict:
    events = db.query(AuditEvent).order_by(AuditEvent.id.asc()).all()
    prev = "GENESIS"
    broken = []
    for ev in events:
        ts = ev.timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        payload = _serialize(ev.event_type, ts.isoformat(), ev.actor_id, json.loads(ev.details_json))
        expected = hashlib.sha256((prev + payload).encode("utf-8")).hexdigest()
        if ev.prev_hash != prev or ev.event_hash != expected:
            broken.append(ev.id)
        prev = ev.event_hash
    return {
        "valid": len(broken) == 0,
        "event_count": len(events),
        "broken_event_ids": broken,
        "head_hash": prev,
    }

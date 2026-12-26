"""Hybrid search: keyword + semantic + metadata filters."""
from __future__ import annotations

import json
import time
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..models import EvidenceRecord, Entity, EntityRecordLink
from .embedding_service import search_semantic, get_model

# Lightweight mode flag exposed
def ai_mode() -> str:
    m = get_model()
    return "semantic" if m is not None else "keyword-only"


def search_records(
    db: Session,
    case_id: int,
    query: str | None = None,
    record_type: str | None = None,
    source: str | None = None,
    sender: str | None = None,
    recipient: str | None = None,
    entity: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    q = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id)

    if record_type:
        q = q.filter(EvidenceRecord.record_type == record_type)
    if source:
        q = q.filter(EvidenceRecord.source.ilike(f"%{source}%"))
    if sender:
        q = q.filter(EvidenceRecord.sender.ilike(f"%{sender}%"))
    if recipient:
        q = q.filter(EvidenceRecord.recipient.ilike(f"%{recipient}%"))
    if date_from:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
            q = q.filter(EvidenceRecord.timestamp_utc >= dt)
        except Exception:
            pass
    if date_to:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
            q = q.filter(EvidenceRecord.timestamp_utc <= dt)
        except Exception:
            pass

    # entity filter
    if entity:
        ent = db.query(Entity).filter(Entity.case_id == case_id, Entity.normalized_value.ilike(f"%{entity.lower()}%")).first()
        if ent:
            ids = [l.record_id for l in ent.links]
            q = q.filter(EvidenceRecord.id.in_(ids)) if ids else q.filter(False)

    # keyword filter
    if query and query.strip():
        kw = f"%{query.strip()}%"
        q = q.filter(or_(
            EvidenceRecord.content.ilike(kw),
            EvidenceRecord.normalized_content.ilike(kw),
            EvidenceRecord.sender.ilike(kw),
            EvidenceRecord.recipient.ilike(kw),
            EvidenceRecord.source.ilike(kw),
        ))

    total = q.count()
    rows = q.order_by(EvidenceRecord.timestamp_utc.desc().nullslast(), EvidenceRecord.id.desc()).offset(offset).limit(limit).all()

    # semantic re-ranking / expansion
    semantic_ids: dict[int, float] = {}
    if query and query.strip() and get_model() is not None:
        sem = search_semantic(case_id, query, top_k=limit * 4)
        for r in sem:
            semantic_ids[r["record_id"]] = r["score"]

    results = []
    for r in rows:
        score = 0.5
        if r.id in semantic_ids:
            score = 0.5 + 0.5 * semantic_ids[r.id]
        elif query:
            # simple keyword relevance
            score = 0.6
        results.append({
            "id": r.id,
            "evidence_id": r.evidence_id,
            "record_type": r.record_type,
            "source": r.source,
            "sender": r.sender,
            "recipient": r.recipient,
            "content": r.content,
            "timestamp_original": r.timestamp_original,
            "timestamp_utc": r.timestamp_utc.isoformat() if r.timestamp_utc else None,
            "timezone": r.timezone,
            "location": json_loads(r.location_json),
            "entities": json_loads(r.entities_json),
            "source_locator": r.source_locator,
            "relevance_score": round(score, 4),
            "match_type": "hybrid" if r.id in semantic_ids else ("keyword" if query else "filter"),
        })

    # If semantic results include records not in keyword set, append top ones
    if semantic_ids and query:
        existing = {r.id for r in rows}
        extra_ids = [rid for rid in semantic_ids if rid not in existing]
        if extra_ids:
            extra_rows = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id, EvidenceRecord.id.in_(extra_ids[:limit])).all()
            for r in extra_rows:
                results.append({
                    "id": r.id,
                    "evidence_id": r.evidence_id,
                    "record_type": r.record_type,
                    "source": r.source,
                    "sender": r.sender,
                    "recipient": r.recipient,
                    "content": r.content,
                    "timestamp_original": r.timestamp_original,
                    "timestamp_utc": r.timestamp_utc.isoformat() if r.timestamp_utc else None,
                    "timezone": r.timezone,
                    "location": json_loads(r.location_json),
                    "entities": json_loads(r.entities_json),
                    "source_locator": r.source_locator,
                    "relevance_score": round(0.5 + 0.5 * semantic_ids.get(r.id, 0.0), 4),
                    "match_type": "semantic",
                })

    # sort by relevance then recency
    results.sort(key=lambda x: (x["relevance_score"], x["timestamp_utc"] or ""), reverse=True)
    results = results[:limit]

    elapsed = (time.perf_counter() - t0) * 1000
    return {
        "query": query,
        "filters": {
            "record_type": record_type, "source": source, "sender": sender,
            "recipient": recipient, "entity": entity, "date_from": date_from, "date_to": date_to,
        },
        "total": total,
        "returned": len(results),
        "results": results,
        "execution_time_ms": round(elapsed, 2),
        "ai_mode": ai_mode(),
    }


def json_loads(s):
    try:
        return json.loads(s or "{}")
    except Exception:
        return {}

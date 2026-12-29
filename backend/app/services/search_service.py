"""Hybrid search: keyword ranking + semantic ranking + metadata filters.

Filtering is always applied before ranking and semantic expansion, so a
record can never bypass a case, type, date, or entity filter through the
semantic index.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import EvidenceRecord, Entity

settings = get_settings()

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "is", "are", "was", "were",
    "be", "been", "at", "by", "from", "that", "this", "it", "as", "about", "into", "please", "find",
    "show", "me", "all", "any", "records", "record", "evidence", "messages", "message", "communications",
    "communication", "what", "which", "who", "when", "where", "how", "did", "does", "do", "have", "has",
    "can", "could", "would", "should", "there", "their", "they", "them", "we", "you", "i",
}


def ai_mode() -> str:
    if settings.lightweight_mode:
        return "keyword-only"
    try:
        from .embedding_service import semantic_available
        return "hybrid" if semantic_available() else "keyword-only"
    except Exception:
        return "keyword-only"


def tokenize(text: str | None) -> list[str]:
    if not text:
        return []
    tokens = re.findall(r"[A-Za-z0-9@._+\-]{2,}", text.lower())
    out = []
    for t in tokens:
        if t in STOPWORDS:
            continue
        # Light stemming so "transfers" matches "transfer"/"transferred".
        if len(t) > 4 and t.endswith("ies") and not t.startswith("http"):
            t = t[:-3] + "y"
        elif len(t) > 4 and t.endswith("s") and not t.endswith("ss") and not t.endswith("us"):
            t = t[:-1]
        if not t or t in STOPWORDS:
            continue
        if t not in out:
            out.append(t)
    return out[:20]


def _parse_dt(value: str | None):
    if not value:
        return None
    s = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _keyword_score(row: EvidenceRecord, terms: list[str], phrase: str) -> float:
    if not terms:
        return 0.0
    haystack = " ".join([
        row.content or "", row.sender or "", row.recipient or "", row.source or "", row.record_type or "",
    ]).lower()
    if phrase and phrase.lower() in haystack:
        phrase_bonus = 0.25
    else:
        phrase_bonus = 0.0
    matched = 0.0
    for t in terms:
        if t in haystack:
            matched += 1.0
            # exact word boundary match is slightly stronger than substring
            if re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", haystack):
                matched += 0.15
    coverage = matched / (len(terms) * 1.15)
    return min(1.0, coverage * 0.85 + phrase_bonus)


def _row_out(r: EvidenceRecord, score: float, keyword_score: float | None, semantic_score: float | None,
             match_type: str, explanation: str) -> dict[str, Any]:
    try:
        loc = json.loads(r.location_json or "{}")
    except Exception:
        loc = {}
    try:
        ents = json.loads(r.entities_json or "[]")
    except Exception:
        ents = []
    return {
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
        "timezone_assumed": r.timezone is None and r.timestamp_utc is not None,
        "location": loc,
        "entities": ents,
        "source_locator": r.source_locator,
        "relevance_score": round(score, 4),
        "keyword_score": round(keyword_score, 4) if keyword_score is not None else None,
        "semantic_score": round(semantic_score, 4) if semantic_score is not None else None,
        "match_type": match_type,
        "match_explanation": explanation,
    }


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
    evidence_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    limit = max(1, min(int(limit or 50), 200))
    offset = max(0, int(offset or 0))
    q = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id)

    if record_type:
        q = q.filter(EvidenceRecord.record_type == record_type)
    if source:
        q = q.filter(EvidenceRecord.source.ilike(f"%{source}%"))
    if sender:
        q = q.filter(EvidenceRecord.sender.ilike(f"%{sender}%"))
    if recipient:
        q = q.filter(EvidenceRecord.recipient.ilike(f"%{recipient}%"))
    if evidence_id is not None:
        q = q.filter(EvidenceRecord.evidence_id == evidence_id)
    dt_from = _parse_dt(date_from)
    dt_to = _parse_dt(date_to)
    if dt_from:
        q = q.filter(EvidenceRecord.timestamp_utc >= dt_from)
    if dt_to:
        q = q.filter(EvidenceRecord.timestamp_utc <= dt_to)

    if entity:
        ent = db.query(Entity).filter(
            Entity.case_id == case_id, Entity.normalized_value.ilike(f"%{entity.lower()}%")
        ).first()
        if ent:
            ids = [l.record_id for l in ent.links]
            q = q.filter(EvidenceRecord.id.in_(ids)) if ids else q.filter(False)
        else:
            q = q.filter(False)

    terms = tokenize(query)
    phrase = " ".join((query or "").split())
    candidates: list[EvidenceRecord]
    if query and query.strip():
        if terms:
            clause = []
            for t in terms:
                kw = f"%{t}%"
                clause.extend([
                    EvidenceRecord.content.ilike(kw),
                    EvidenceRecord.normalized_content.ilike(kw),
                    EvidenceRecord.sender.ilike(kw),
                    EvidenceRecord.recipient.ilike(kw),
                    EvidenceRecord.source.ilike(kw),
                    EvidenceRecord.record_type.ilike(kw),
                ])
            candidates = q.filter(or_(*clause)).all()
        else:
            # Only stop words: fall back to literal phrase match on content.
            kw = f"%{query.strip()}%"
            candidates = q.filter(or_(EvidenceRecord.content.ilike(kw), EvidenceRecord.sender.ilike(kw),
                                      EvidenceRecord.recipient.ilike(kw))).all()
    else:
        candidates = q.all()

    allowed_ids = {r.id for r in candidates}
    keyword_scores: dict[int, float] = {}
    for r in candidates:
        ks = _keyword_score(r, terms, phrase) if (query and query.strip() and terms) else 1.0
        if terms and ks <= 0:
            continue
        keyword_scores[r.id] = ks

    semantic_scores: dict[int, float] = {}
    semantic_used = False
    if query and query.strip() and ai_mode() == "hybrid":
        try:
            from .embedding_service import search_semantic
            sem = search_semantic(case_id, query, top_k=min(limit * 4, 200))
            semantic_used = bool(sem)
            for item in sem:
                rid = item["record_id"]
                if rid in allowed_ids:
                    semantic_scores[rid] = max(0.0, min(1.0, float(item["score"])))
        except Exception:
            semantic_scores = {}

    # Merge keyword candidates and (filtered) semantic candidates.
    all_ids = set(keyword_scores.keys()) | set(semantic_scores.keys())
    row_map = {r.id: r for r in candidates}
    missing = [rid for rid in semantic_scores if rid not in row_map]
    if missing:
        for r in db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id, EvidenceRecord.id.in_(missing)).all():
            row_map[r.id] = r

    results: list[dict[str, Any]] = []
    for rid in all_ids:
        r = row_map.get(rid)
        if r is None or r.case_id != case_id:
            continue
        ks = keyword_scores.get(rid)
        ss = semantic_scores.get(rid)
        if ks is not None and ss is not None:
            score = 0.55 * ss + 0.45 * ks
            mtype = "hybrid"
            expl = f"keyword={ks:.2f} (terms matched in text/fields), semantic={ss:.2f} (embedding similarity)"
        elif ss is not None:
            score = ss
            mtype = "semantic"
            expl = f"semantic={ss:.2f} (embedding similarity; passed all metadata filters)"
        else:
            score = ks if ks is not None else 0.0
            mtype = "keyword" if query else "filter"
            expl = f"keyword={score:.2f} (terms matched in text/fields)" if query else "metadata filter match"
        results.append(_row_out(r, score, ks, ss, mtype, expl))

    results.sort(key=lambda x: (x["relevance_score"], x["timestamp_utc"] or ""), reverse=True)
    total = len(results)
    page = results[offset:offset + limit]

    elapsed = (time.perf_counter() - t0) * 1000
    return {
        "query": query,
        "filters": {
            "record_type": record_type, "source": source, "sender": sender,
            "recipient": recipient, "entity": entity, "date_from": date_from, "date_to": date_to,
            "evidence_id": evidence_id,
        },
        "total": total,
        "returned": len(page),
        "results": page,
        "execution_time_ms": round(elapsed, 2),
        "ai_mode": ai_mode(),
        "semantic_used": semantic_used,
        "ranking": "hybrid (0.55 semantic + 0.45 keyword)" if semantic_used else "keyword coverage + phrase bonus",
    }

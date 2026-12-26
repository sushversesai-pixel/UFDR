"""Evidence ingestion: save, hash, parse, normalize, persist, index."""
from __future__ import annotations

import json
import mimetypes
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (
    Case, Device, Evidence, EvidenceRecord, Entity, EntityRecordLink,
)
from .parsers import parse_file, ParserError
from .hashing import sha256_file
from .audit_service import append_event
from .entity_service import extract_entities

settings = get_settings()


FIELD_ALIASES = {
    "sender": ["sender", "from", "from_number", "src", "source_number", "caller", "originator"],
    "recipient": ["recipient", "to", "to_number", "dst", "destination_number", "callee"],
    "content": ["content", "message", "body", "text", "description", "note", "value", "data"],
    "timestamp": ["timestamp", "time", "date", "datetime", "created_at", "event_time", "ts"],
    "record_type": ["type", "record_type", "event_type", "category", "kind"],
    "location": ["location", "gps", "coordinates", "lat", "lon", "latitude", "longitude"],
    "source": ["source", "app", "application", "platform", "source_app"],
}


def _get_field(rec: dict, key: str) -> Any:
    for alias in FIELD_ALIASES.get(key, [key]):
        if alias in rec:
            return rec[alias]
        for k in rec:
            if k.lower() == alias.lower():
                return rec[k]
    return None


def _infer_record_type(rec: dict) -> str:
    rt = _get_field(rec, "record_type")
    if rt:
        v = str(rt).lower()
        if "sms" in v or "message" in v or "chat" in v or "whatsapp" in v:
            return "message"
        if "call" in v:
            return "call"
        if "contact" in v:
            return "contact"
        if "location" in v or "gps" in v:
            return "location"
        if "browser" in v:
            return "browser"
        if "file" in v:
            return "file"
        return v
    # heuristic by fields
    if _get_field(rec, "sender") or _get_field(rec, "recipient"):
        if _get_field(rec, "content"):
            return "message"
    if "duration" in {k.lower() for k in rec}:
        return "call"
    if "latitude" in {k.lower() for k in rec} or "longitude" in {k.lower() for k in rec}:
        return "location"
    return "event"


def _normalize_timestamp(val: Any) -> tuple[str | None, datetime | None, str | None]:
    if val is None or val == "":
        return None, None, None
    s = str(val).strip()
    # try common formats
    formats = [
        "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%SZ", "%d/%m/%Y %H:%M:%S", "%m/%d/%Y %H:%M:%S",
        "%Y-%m-%d", "%d-%m-%Y %H:%M:%S",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return s, dt.astimezone(timezone.utc), "UTC"
        except ValueError:
            continue
    # epoch
    try:
        num = float(s)
        if num > 1e12:
            num /= 1000.0
        dt = datetime.fromtimestamp(num, tz=timezone.utc)
        return s, dt, "UTC"
    except ValueError:
        pass
    return s, None, None


def _location_from_rec(rec: dict) -> dict:
    loc = {}
    lat = None
    lon = None
    for k, v in rec.items():
        kl = k.lower()
        if kl in ("latitude", "lat"):
            try:
                lat = float(v)
            except (ValueError, TypeError):
                pass
        if kl in ("longitude", "lon", "lng"):
            try:
                lon = float(v)
            except (ValueError, TypeError):
                pass
    if lat is not None and lon is not None:
        loc["latitude"] = lat
        loc["longitude"] = lon
    # nested location field
    lval = _get_field(rec, "location")
    if isinstance(lval, dict):
        loc.update(lval)
    elif isinstance(lval, str) and lval.strip():
        loc["description"] = lval.strip()
    # any key containing location
    for k, v in rec.items():
        if "location" in k.lower() or "address" in k.lower() or "place" in k.lower():
            if k.lower() not in ("location",):
                loc[k] = v
    return loc


def _content_from_rec(rec: dict) -> str:
    c = _get_field(rec, "content")
    if c is None:
        # concatenate all string fields
        parts = []
        for k, v in rec.items():
            if isinstance(v, (str, int, float)) and k not in ("_source_file", "_table"):
                parts.append(f"{k}: {v}")
        return " | ".join(parts)
    return str(c)


def normalize_record(rec: dict, case_id: int, evidence_id: int) -> EvidenceRecord:
    rt = _infer_record_type(rec)
    sender = _get_field(rec, "sender")
    recipient = _get_field(rec, "recipient")
    content = _content_from_rec(rec)
    ts_raw, ts_utc, tz = _normalize_timestamp(_get_field(rec, "timestamp"))
    loc = _location_from_rec(rec)
    source = _get_field(rec, "source")
    if source is None:
        source = rec.get("_source_file") or rec.get("_table") or "unknown"
    # source locator
    locator_parts = []
    if rec.get("_table"):
        locator_parts.append(f"table={rec['_table']}")
    if rec.get("_source_file"):
        locator_parts.append(f"file={rec['_source_file']}")
    # include a hash-ish pointer
    locator = "; ".join(locator_parts) if locator_parts else ""
    entities = extract_entities(content + " " + str(sender or "") + " " + str(recipient or ""))
    normalized_content = " ".join(content.lower().split())
    return EvidenceRecord(
        case_id=case_id,
        evidence_id=evidence_id,
        record_type=rt,
        source=str(source),
        sender=str(sender) if sender is not None else None,
        recipient=str(recipient) if recipient is not None else None,
        content=content,
        normalized_content=normalized_content,
        timestamp_original=ts_raw,
        timestamp_utc=ts_utc,
        timezone=tz,
        location_json=json.dumps(loc, default=str),
        entities_json=json.dumps(entities),
        source_locator=locator,
        metadata_json=json.dumps({k: v for k, v in rec.items()}, default=str),
    )


def ingest_evidence(
    db: Session,
    case: Case,
    file_path: Path,
    original_filename: str,
    uploader_id: int,
    device_id: int | None = None,
) -> Evidence:
    settings.ensure_dirs() if hasattr(settings, "ensure_dirs") else None
    file_hash = sha256_file(file_path)
    # duplicate detection
    dup = db.query(Evidence).filter(Evidence.case_id == case.id, Evidence.file_hash == file_hash).first()
    size = file_path.stat().st_size
    mime = mimetypes.guess_type(original_filename)[0] or "application/octet-stream"
    evidence = Evidence(
        case_id=case.id,
        device_id=device_id,
        original_filename=original_filename,
        stored_path=str(file_path),
        file_hash=file_hash,
        file_size=size,
        mime_type=mime,
        evidence_type="unknown",
        source_format="unknown",
        uploader_id=uploader_id,
        processing_status="processing",
    )
    db.add(evidence)
    db.commit()
    db.refresh(evidence)

    # audit ingestion
    append_event(db, "evidence_ingested", case_id=case.id, actor_id=uploader_id,
                 target_type="evidence", target_id=evidence.id,
                 details={"filename": original_filename, "sha256": file_hash, "size": size})

    if dup:
        evidence.duplicate_of = dup.id
        evidence.processing_status = "completed"
        evidence.record_count = 0
        db.commit()
        return evidence

    try:
        fmt, records, _ = parse_file(file_path)
        evidence.source_format = fmt
        # infer evidence type from records
        rtypes = {r.get("record_type") or r.get("type") or r.get("kind") for r in records if isinstance(r, dict)}
        evidence.evidence_type = fmt
        # normalize & persist records
        rec_objs = []
        for rec in records:
            if not isinstance(rec, dict):
                rec = {"value": rec}
            nr = normalize_record(rec, case.id, evidence.id)
            rec_objs.append(nr)
        # batch insert
        db.bulk_save_objects(rec_objs)
        db.commit()
        # refresh to get ids? We'll re-query
        db_records = db.query(EvidenceRecord).filter(EvidenceRecord.evidence_id == evidence.id).all()
        evidence.record_count = len(db_records)
        evidence.processing_status = "completed"
        db.commit()

        # Entity aggregation
        _aggregate_entities(db, case.id, db_records)

        # Vector index
        try:
            from .embedding_service import index_records
            index_records(case.id, db_records)
        except Exception as e:
            pass

        append_event(db, "evidence_processed", case_id=case.id, actor_id=uploader_id,
                     target_type="evidence", target_id=evidence.id,
                     details={"format": fmt, "records": len(db_records)})
    except Exception as e:
        evidence.processing_status = "failed"
        evidence.processing_error = str(e)
        db.commit()
        append_event(db, "evidence_processing_failed", case_id=case.id, actor_id=uploader_id,
                     target_type="evidence", target_id=evidence.id, details={"error": str(e)})
    return evidence


def _aggregate_entities(db: Session, case_id: int, records: list[EvidenceRecord]) -> None:
    from collections import Counter, defaultdict
    # Collect entities per record
    entity_to_records: dict[tuple[str, str], list[int]] = defaultdict(list)
    for rec in records:
        try:
            ents = json.loads(rec.entities_json or "[]")
        except Exception:
            ents = []
        for e in ents:
            etype = e.get("type")
            val = e.get("value")
            if not etype or not val:
                continue
            norm = str(val).strip().lower()
            entity_to_records[(etype, norm)].append(rec.id)

    for (etype, norm), rec_ids in entity_to_records.items():
        # find representative original value
        orig_val = None
        for rec in records:
            if rec.id in rec_ids:
                try:
                    ents = json.loads(rec.entities_json or "[]")
                except Exception:
                    ents = []
                for e in ents:
                    if e.get("type") == etype and str(e.get("value", "")).strip().lower() == norm:
                        orig_val = e.get("value")
                        break
            if orig_val:
                break
        if orig_val is None:
            orig_val = norm
        # timestamps
        recs = [r for r in records if r.id in rec_ids]
        first = min((r.timestamp_utc for r in recs if r.timestamp_utc), default=None)
        last = max((r.timestamp_utc for r in recs if r.timestamp_utc), default=None)
        ent = db.query(Entity).filter(Entity.case_id == case_id, Entity.entity_type == etype, Entity.normalized_value == norm).first()
        if not ent:
            ent = Entity(case_id=case_id, entity_type=etype, value=str(orig_val), normalized_value=norm,
                         frequency=len(rec_ids), first_seen=first, last_seen=last)
            db.add(ent)
            db.commit()
            db.refresh(ent)
        else:
            ent.frequency = (ent.frequency or 0) + len(rec_ids)
            if first and (ent.first_seen is None or first < ent.first_seen):
                ent.first_seen = first
            if last and (ent.last_seen is None or last > ent.last_seen):
                ent.last_seen = last
            db.commit()
        # links
        for rid in rec_ids:
            exists = db.query(EntityRecordLink).filter(EntityRecordLink.entity_id == ent.id, EntityRecordLink.record_id == rid).first()
            if not exists:
                db.add(EntityRecordLink(entity_id=ent.id, record_id=rid))
        db.commit()

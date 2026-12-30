"""Evidence ingestion: save, hash, parse, normalize, persist, index."""
from __future__ import annotations

import json
import mimetypes
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (
    Case, Device, Evidence, EvidenceRecord, Entity, EntityRecordLink,
)
from .parsers import parse_file, ParserError, detect_format
from .hashing import sha256_file, sha256_bytes
from .audit_service import append_event
from .entity_service import extract_entities, normalize_entity

settings = get_settings()


FIELD_ALIASES = {
    "sender": ["sender", "from", "from_number", "src", "source_number", "caller", "originator"],
    "recipient": ["recipient", "to", "to_number", "dst", "destination_number", "callee"],
    "content": ["content", "message", "body", "text", "description", "note", "value", "data"],
    "timestamp": ["timestamp", "time", "date", "datetime", "created_at", "event_time", "ts"],
    "record_type": ["type", "record_type", "event_type", "category", "kind"],
    "location": ["location", "gps", "coordinates", "lat", "lon", "latitude", "longitude"],
    "source": ["source", "app", "application", "platform", "source_app"],
    "timezone": ["timezone", "tz", "time_zone", "utc_offset"],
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
        return v[:64]
    if (_get_field(rec, "sender") or _get_field(rec, "recipient")) and _get_field(rec, "content"):
        return "message"
    if "duration" in {k.lower() for k in rec}:
        return "call"
    if "latitude" in {k.lower() for k in rec} or "longitude" in {k.lower() for k in rec}:
        return "location"
    return "event"


NAIVE_FORMATS = [
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M",
    "%d/%m/%Y %H:%M:%S", "%m/%d/%Y %H:%M:%S", "%Y-%m-%d", "%d-%m-%Y %H:%M:%S",
]
AWARE_FORMATS = [
    "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z",
    "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S %z",
]


def _normalize_timestamp(val: Any, explicit_tz: Any = None) -> tuple[str | None, datetime | None, str | None, bool]:
    """Return (original_raw, utc_datetime, timezone_name_or_None, tz_was_assumed).

    A timestamp without timezone information is never silently labelled UTC:
    `timezone` stays None and `tz_was_assumed` is True. The value is still
    placed in timestamp_utc (treated as UTC) so ordering remains possible, but
    downstream views report it as assumed, not verified.
    """
    if val is None or val == "":
        return None, None, None, False
    raw = str(val).strip()
    tz_label = str(explicit_tz).strip() if explicit_tz not in (None, "") else None
    # ISO 8601 first (supports embedded offsets and Z)
    try:
        iso = raw.replace("Z", "+00:00") if raw.endswith("Z") else raw
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is not None:
            return raw, dt.astimezone(timezone.utc), tz_label or dt.tzname() or "UTC offset", False
        # naive
        return raw, dt.replace(tzinfo=timezone.utc), tz_label, True
    except ValueError:
        pass
    for fmt in AWARE_FORMATS:
        try:
            dt = datetime.strptime(raw, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return raw, dt.astimezone(timezone.utc), tz_label or dt.tzname() or "UTC offset", False
        except ValueError:
            continue
    for fmt in NAIVE_FORMATS:
        try:
            dt = datetime.strptime(raw, fmt)
            return raw, dt.replace(tzinfo=timezone.utc), tz_label, True
        except ValueError:
            continue
    try:
        num = float(raw)
        if num > 1e12:
            num /= 1000.0
        dt = datetime.fromtimestamp(num, tz=timezone.utc)
        return raw, dt, tz_label or "UTC (epoch)", False
    except ValueError:
        pass
    return raw, None, tz_label, False


def _location_from_rec(rec: dict) -> dict:
    loc: dict[str, Any] = {}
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
    lval = _get_field(rec, "location")
    if isinstance(lval, dict):
        loc.update(lval)
        for key in ("latitude", "longitude"):
            if key in lval and lat is None:
                try:
                    if key == "latitude":
                        lat = float(lval[key])
                    else:
                        lon = float(lval[key])
                except (ValueError, TypeError):
                    pass
    elif isinstance(lval, str) and lval.strip():
        loc["description"] = lval.strip()
    for k, v in rec.items():
        if ("location" in k.lower() or "address" in k.lower() or "place" in k.lower()) and k.lower() != "location":
            loc[k] = v
    if lat is not None and lon is not None:
        valid = (-90.0 <= lat <= 90.0) and (-180.0 <= lon <= 180.0)
        loc["latitude"] = lat
        loc["longitude"] = lon
        loc["valid_coordinates"] = valid
        if not valid:
            loc["invalid_reason"] = "latitude/longitude out of range"
    return loc


def _content_from_rec(rec: dict) -> str:
    c = _get_field(rec, "content")
    if c is None:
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
    ts_raw, ts_utc, tz, assumed = _normalize_timestamp(_get_field(rec, "timestamp"), _get_field(rec, "timezone"))
    loc = _location_from_rec(rec)
    source = _get_field(rec, "source")
    if source is None:
        source = rec.get("_source_file") or rec.get("_table") or "unknown"
    locator_parts = []
    if rec.get("_table"):
        locator_parts.append(f"table={rec['_table']}")
    if rec.get("_source_file"):
        locator_parts.append(f"file={rec['_source_file']}")
    locator = "; ".join(locator_parts)
    entities = extract_entities(content + " " + str(sender or "") + " " + str(recipient or ""))
    normalized_content = " ".join(content.lower().split())
    meta = {k: v for k, v in rec.items()}
    if assumed:
        meta["_ufdr_timezone_assumed"] = True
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
        metadata_json=json.dumps(meta, default=str),
    )


def plaintext_hash(stored_path: str) -> str | None:
    """SHA-256 of the original (decrypted) evidence bytes, or None if missing."""
    from .crypto_service import is_encrypted_file, read_plaintext
    p = Path(stored_path)
    if not p.exists():
        return None
    if is_encrypted_file(p):
        return sha256_bytes(read_plaintext(p))
    return sha256_file(p)


def ingest_evidence(
    db: Session,
    case: Case,
    file_path: Path,
    original_filename: str,
    uploader_id: int,
    device_id: int | None = None,
) -> Evidence:
    file_hash = sha256_file(file_path)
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

    append_event(db, "evidence_ingested", case_id=case.id, actor_id=uploader_id,
                 target_type="evidence", target_id=evidence.id,
                 details={"filename": original_filename, "sha256": file_hash, "size": size})

    if dup:
        evidence.duplicate_of = dup.id
        evidence.processing_status = "completed"
        evidence.record_count = 0
        db.commit()
        return evidence

    temp_plain: Path | None = None
    try:
        # Optional encryption at rest. SHA-256 above was computed on plaintext.
        from .crypto_service import encrypt_file_in_place, is_encrypted_file, decrypt_to_temp
        encrypt_file_in_place(file_path)
        parse_path = file_path
        if is_encrypted_file(file_path):
            temp_plain = decrypt_to_temp(file_path, settings.data_dir / "tmp")
            parse_path = temp_plain
        fmt, records, _ = parse_file(parse_path)
        if not records and fmt != "zip":
            raise ParserError("No records could be parsed from the file")
        evidence.source_format = fmt
        evidence.evidence_type = fmt
        rec_objs = []
        for rec in records:
            if not isinstance(rec, dict):
                rec = {"value": rec}
            rec_objs.append(normalize_record(rec, case.id, evidence.id))
        db.bulk_save_objects(rec_objs)
        db.commit()
        db_records = db.query(EvidenceRecord).filter(EvidenceRecord.evidence_id == evidence.id).all()
        evidence.record_count = len(db_records)
        evidence.processing_status = "completed"
        db.commit()

        _aggregate_entities(db, case.id, db_records)

        try:
            # Rebuild the whole case index so earlier uploads stay searchable.
            from .embedding_service import rebuild_index
            rebuild_index(db, case.id)
        except Exception:
            pass

        append_event(db, "evidence_processed", case_id=case.id, actor_id=uploader_id,
                     target_type="evidence", target_id=evidence.id,
                     details={"format": fmt, "records": len(db_records)})
    except Exception as e:
        evidence.processing_status = "failed"
        evidence.processing_error = str(e)[:1000]
        db.commit()
        append_event(db, "evidence_processing_failed", case_id=case.id, actor_id=uploader_id,
                     target_type="evidence", target_id=evidence.id, details={"error": str(e)[:500]})
    finally:
        if temp_plain is not None and temp_plain.exists():
            try:
                os.remove(temp_plain)
            except OSError:
                pass
    return evidence


def _aggregate_entities(db: Session, case_id: int, records: list[EvidenceRecord]) -> None:
    from collections import defaultdict
    entity_to_records: dict[tuple[str, str], list[int]] = defaultdict(list)
    entity_display: dict[tuple[str, str], str] = {}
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
            norm = normalize_entity(etype, str(val))
            if not norm:
                continue
            if rec.id not in entity_to_records[(etype, norm)]:
                entity_to_records[(etype, norm)].append(rec.id)
            entity_display.setdefault((etype, norm), str(val))

    for (etype, norm), rec_ids in entity_to_records.items():
        recs = [r for r in records if r.id in rec_ids]
        first = min((r.timestamp_utc for r in recs if r.timestamp_utc), default=None)
        last = max((r.timestamp_utc for r in recs if r.timestamp_utc), default=None)
        ent = db.query(Entity).filter(Entity.case_id == case_id, Entity.entity_type == etype, Entity.normalized_value == norm).first()
        if not ent:
            ent = Entity(case_id=case_id, entity_type=etype, value=entity_display.get((etype, norm), norm),
                         normalized_value=norm, frequency=len(rec_ids), first_seen=first, last_seen=last)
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
        for rid in rec_ids:
            exists = db.query(EntityRecordLink).filter(EntityRecordLink.entity_id == ent.id, EntityRecordLink.record_id == rid).first()
            if not exists:
                db.add(EntityRecordLink(entity_id=ent.id, record_id=rid))
        db.commit()

"""Location intelligence helpers."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..models import EvidenceRecord, Evidence

EARTH_RADIUS_KM = 6371.0
PLAUSIBLE_SPEED_KMH = 900.0  # faster than a commercial jet cruising speed


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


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


def get_locations(db: Session, case_id: int, date_from=None, date_to=None,
                  device_id: int | None = None, source: str | None = None) -> dict:
    q = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id)
    if source:
        q = q.filter(EvidenceRecord.source.ilike(f"%{source}%"))
    if device_id is not None:
        ev_ids = [e.id for e in db.query(Evidence).filter(Evidence.case_id == case_id, Evidence.device_id == device_id).all()]
        q = q.filter(EvidenceRecord.evidence_id.in_(ev_ids)) if ev_ids else q.filter(False)
    rows = q.all()
    dt_from = _parse_dt(date_from)
    dt_to = _parse_dt(date_to)

    ev_map = {e.id: e for e in db.query(Evidence).filter(Evidence.case_id == case_id).all()}
    events = []
    invalid_coordinates = 0
    missing_coordinates = 0
    missing_timestamps = 0

    for r in rows:
        try:
            loc = json.loads(r.location_json or "{}")
        except Exception:
            loc = {}
        if not isinstance(loc, dict):
            loc = {}
        has_any_coord = "latitude" in loc or "longitude" in loc
        if not has_any_coord:
            if r.record_type == "location":
                missing_coordinates += 1
            continue
        lat = loc.get("latitude")
        lon = loc.get("longitude")
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            invalid_coordinates += 1
            continue
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            invalid_coordinates += 1
            continue
        if r.timestamp_utc is None:
            missing_timestamps += 1
            continue
        if dt_from and r.timestamp_utc < dt_from:
            continue
        if dt_to and r.timestamp_utc > dt_to:
            continue
        ev = ev_map.get(r.evidence_id)
        events.append({
            "record_id": r.id,
            "evidence_id": r.evidence_id,
            "evidence_sha256": ev.file_hash if ev else None,
            "evidence_filename": ev.original_filename if ev else None,
            "device_id": ev.device_id if ev else None,
            "timestamp_utc": r.timestamp_utc.isoformat(),
            "timestamp_original": r.timestamp_original,
            "timezone_assumed": r.timezone is None,
            "latitude": float(lat),
            "longitude": float(lon),
            "location_name": loc.get("description") or loc.get("location") or "",
            "source": r.source,
            "record_type": r.record_type,
            "content": (r.content or "")[:200],
            "source_locator": r.source_locator,
            "location": loc,
        })

    events.sort(key=lambda e: (e["timestamp_utc"], e["record_id"]))

    transitions = []
    flags = []
    for i in range(1, len(events)):
        prev, cur = events[i - 1], events[i]
        try:
            dt_prev = datetime.fromisoformat(prev["timestamp_utc"])
            dt_cur = datetime.fromisoformat(cur["timestamp_utc"])
            hours = (dt_cur - dt_prev).total_seconds() / 3600.0
            dist = _haversine(prev["latitude"], prev["longitude"], cur["latitude"], cur["longitude"])
            speed = (dist / hours) if hours > 0 else None
            if hours <= 0:
                transitions.append({
                    "from_record_id": prev["record_id"], "to_record_id": cur["record_id"],
                    "distance_km": round(dist, 2), "hours": round(hours, 3),
                    "speed_kmh": None, "same_timestamp": True,
                    "note": "Same or non-increasing timestamp; speed cannot be computed. Ordering may be uncertain.",
                })
                continue
            suspicious = speed is not None and speed > PLAUSIBLE_SPEED_KMH
            t = {
                "from_record_id": prev["record_id"],
                "to_record_id": cur["record_id"],
                "from": [prev["latitude"], prev["longitude"]],
                "to": [cur["latitude"], cur["longitude"]],
                "distance_km": round(dist, 2),
                "hours": round(hours, 3),
                "speed_kmh": round(speed, 2) if speed is not None else None,
                "impossible_travel_flag": suspicious,
                "timezone_assumed": bool(prev.get("timezone_assumed") or cur.get("timezone_assumed")),
            }
            transitions.append(t)
            if suspicious:
                flags.append({
                    "from_record_id": prev["record_id"],
                    "to_record_id": cur["record_id"],
                    "from_evidence_id": prev["evidence_id"],
                    "to_evidence_id": cur["evidence_id"],
                    "from_source_locator": prev["source_locator"],
                    "to_source_locator": cur["source_locator"],
                    "distance_km": round(dist, 2),
                    "hours": round(hours, 3),
                    "speed_kmh": round(speed, 2),
                    "threshold_kmh": PLAUSIBLE_SPEED_KMH,
                    "note": (
                        "Calculated travel speed exceeds the 900 km/h plausibility threshold. "
                        "Possible causes: inaccurate timestamps, timezone assumptions, GPS error, "
                        "spoofed or shared device, or multiple devices. This is a lead, not proof."
                    ),
                })
        except Exception:
            continue

    return {
        "total": len(events),
        "events": events,
        "transitions": transitions,
        "impossible_travel_flags": flags,
        "invalid_coordinates": invalid_coordinates,
        "missing_coordinates": missing_coordinates,
        "missing_timestamps": missing_timestamps,
        "methodology": {
            "distance": "Haversine great-circle distance on a spherical Earth of radius 6371 km.",
            "speed": "speed = distance_km / hours between consecutive timestamp-sorted location records.",
            "timestamp_assumption": "Records without source timezone are treated as UTC; flags on such records have higher uncertainty.",
            "threshold": f"Impossible travel is flagged above {PLAUSIBLE_SPEED_KMH:.0f} km/h (approximate commercial jet cruise speed).",
            "uncertainty": "GPS accuracy, clock drift, timezone errors, and multiple devices can create false positives.",
        },
        "coordinates_note": "Coordinates are processed locally. The map view uses an offline SVG projection and sends no coordinates to external map providers.",
    }

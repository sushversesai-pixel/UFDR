"""Location intelligence helpers."""
from __future__ import annotations

import json
import math
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import EvidenceRecord


def _haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1 = math.radians(lat1); p2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(a))


def get_locations(db: Session, case_id: int, date_from=None, date_to=None) -> dict:
    rows = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id).all()
    events = []
    for r in rows:
        try:
            loc = json.loads(r.location_json or "{}")
        except Exception:
            loc = {}
        lat = loc.get("latitude")
        lon = loc.get("longitude")
        if lat is None or lon is None:
            continue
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
        events.append({
            "record_id": r.id,
            "timestamp_utc": r.timestamp_utc.isoformat(),
            "latitude": lat,
            "longitude": lon,
            "source": r.source,
            "content": r.content[:200],
            "location": loc,
        })
    events.sort(key=lambda e: e["timestamp_utc"])

    # impossible travel flags
    flags = []
    for i in range(1, len(events)):
        prev = events[i-1]; cur = events[i]
        try:
            dt_prev = datetime.fromisoformat(prev["timestamp_utc"])
            dt_cur = datetime.fromisoformat(cur["timestamp_utc"])
            hours = (dt_cur - dt_prev).total_seconds() / 3600.0
            if hours <= 0:
                continue
            dist = _haversine(prev["latitude"], prev["longitude"], cur["latitude"], cur["longitude"])
            speed = dist / hours
            if speed > 900:  # km/h, faster than commercial jet ~ unlikely
                flags.append({
                    "from_record_id": prev["record_id"],
                    "to_record_id": cur["record_id"],
                    "distance_km": round(dist, 2),
                    "hours": round(hours, 2),
                    "speed_kmh": round(speed, 2),
                    "note": "Travel speed exceeds plausible threshold; may be data error or GPS spoofing. Uncertainty: timestamps may be inaccurate.",
                })
        except Exception:
            pass

    return {"total": len(events), "events": events, "impossible_travel_flags": flags}

"""Deterministic synthetic forensic dataset generator."""
from __future__ import annotations

import json
import random
import shutil
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (
    Anomaly, Bookmark, Case, CaseNote, Device, Entity, Evidence, EvidenceRecord,
    Report, User,
)

settings = get_settings()
from .ingestion import normalize_record
from .hashing import sha256_bytes
from .audit_service import append_event


FIRST_NAMES = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Sam", "Jamie"]
LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis"]
LOCATIONS = [
    (40.7128, -74.0060, "New York Office"),
    (34.0522, -118.2437, "Los Angeles Warehouse"),
    (41.8781, -87.6298, "Chicago Transit"),
    (29.7604, -95.3698, "Houston Site"),
]
CONTACTS = ["+1 (555) 019-2834", "+1 (555) 830-1129", "alex.smith@example.com", "unknown@protonmail.example"]


def generate_case(db: Session, owner: User, size: str = "small", seed: int = 42,
                  case_id: str | None = None, title: str | None = None) -> dict:
    rnd = random.Random(seed)
    rng_days = {"small": 7, "medium": 30, "large": 90}.get(size, 7)
    n_msgs = {"small": 60, "medium": 400, "large": 2000}.get(size, 60)

    cid = case_id or f"DEMO-{seed}-{size.upper()}"
    existing = db.query(Case).filter(Case.case_id == cid).first()
    if existing:
        # Regenerate in place. The case row and its append-only audit events are
        # kept so the hash-linked chain stays valid. Only derived data is removed.
        for rep in db.query(Report).filter(Report.case_id == existing.id).all():
            report_file = settings.data_dir / "reports" / rep.filename
            if report_file.exists():
                report_file.unlink()
        for model in (Anomaly, Bookmark, CaseNote, Report, Entity, EvidenceRecord, Evidence, Device):
            for row in db.query(model).filter(model.case_id == existing.id).all():
                db.delete(row)
        db.flush()
        for p in (settings.vector_dir / f"case_{existing.id}.faiss", settings.vector_dir / f"case_{existing.id}.json"):
            if p.exists():
                p.unlink()
        old_uploads = settings.upload_dir / f"case_{existing.id}"
        if old_uploads.exists():
            shutil.rmtree(old_uploads, ignore_errors=True)
        case = existing
        case.title = title or "Synthetic Demonstration Case"
        case.description = "Deterministic synthetic forensic dataset for demonstration and evaluation. All data is fictional."
        case.status = "open"
        case.priority = "medium"
        case.archived = False
        case.owner_id = owner.id
        db.commit()
        db.refresh(case)
    else:
        case = Case(
            case_id=cid,
            title=title or "Synthetic Demonstration Case",
            description="Deterministic synthetic forensic dataset for demonstration and evaluation. All data is fictional.",
            status="open",
            priority="medium",
            owner_id=owner.id,
        )
        db.add(case)
        db.commit()
        db.refresh(case)

    device = Device(case_id=case.id, name="Synthetic Phone A", device_type="mobile", metadata_json=json.dumps({"os": "Android 14"}))
    db.add(device)
    db.commit()
    db.refresh(device)

    # Synthetic evidence file (JSON) on disk
    base_time = datetime.now(timezone.utc) - timedelta(days=rng_days)
    records_raw = []
    contacts = [f"{rnd.choice(FIRST_NAMES)} {rnd.choice(LAST_NAMES)}" for _ in range(6)]
    contacts = list(dict.fromkeys(contacts))[:5]
    phones = [f"+1 (555) {rnd.randint(100,999)}-{rnd.randint(1000,9999)}" for _ in range(5)]

    # normal traffic
    for i in range(n_msgs):
        day_offset = rnd.randint(0, rng_days - 1)
        hour = rnd.choice([9, 10, 11, 12, 13, 14, 15, 16, 17, 18])
        if rnd.random() < 0.15:
            hour = rnd.choice([0, 1, 2, 3])
        ts = base_time + timedelta(days=day_offset, hours=hour, minutes=rnd.randint(0, 59))
        sender = rnd.choice(contacts + phones)
        recipient = rnd.choice(contacts + phones)
        content_choices = [
            "Hey, are we still meeting tomorrow?",
            "Please send the invoice for the project.",
            "Can you call me back when you get this?",
            "Thanks for the update.",
            "Let's grab lunch next week.",
            "I transferred $500 to your account.",
            "Meeting at the downtown office at 3pm.",
            "Did you receive the package?",
        ]
        content = rnd.choice(content_choices)
        if rnd.random() < 0.05:
            content = "Urgent: transfer $10,000 to account 9876543210"
        loc = rnd.choice(LOCATIONS) if rnd.random() < 0.3 else None
        rec = {
            "type": "message",
            "sender": sender,
            "recipient": recipient,
            "content": content,
            "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
            "source": rnd.choice(["SMS", "WhatsApp", "Signal"]),
        }
        if loc:
            rec["latitude"] = loc[0]
            rec["longitude"] = loc[1]
            rec["location"] = loc[2]
        records_raw.append(rec)

    # calls
    for i in range(max(5, n_msgs // 8)):
        ts = base_time + timedelta(days=rnd.randint(0, rng_days - 1), hours=rnd.randint(8, 20), minutes=rnd.randint(0, 59))
        records_raw.append({
            "type": "call",
            "sender": rnd.choice(phones),
            "recipient": rnd.choice(phones),
            "content": f"Call duration {rnd.randint(30, 600)} seconds",
            "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
            "source": "CallLog",
            "duration": rnd.randint(30, 600),
        })

    # location events
    for i in range(max(5, n_msgs // 10)):
        loc = rnd.choice(LOCATIONS)
        ts = base_time + timedelta(days=rnd.randint(0, rng_days - 1), hours=rnd.randint(0, 23), minutes=rnd.randint(0, 59))
        records_raw.append({
            "type": "location",
            "content": f"Location recorded: {loc[2]}",
            "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
            "source": "GPS",
            "latitude": loc[0],
            "longitude": loc[1],
            "location": loc[2],
        })

    # newly observed contact (anomaly) - a contact appearing once
    records_raw.append({
        "type": "message",
        "sender": "ghost.contact@example.com",
        "recipient": contacts[0],
        "content": "One-time message from new contact.",
        "timestamp": (base_time + timedelta(days=2, hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
        "source": "Email",
    })

    # impossible travel: two locations far apart within short time
    records_raw.append({
        "type": "location",
        "content": "Location recorded: New York Office",
        "timestamp": (base_time + timedelta(days=3, hours=10)).strftime("%Y-%m-%d %H:%M:%S"),
        "source": "GPS",
        "latitude": 40.7128, "longitude": -74.0060, "location": "New York Office",
    })
    records_raw.append({
        "type": "location",
        "content": "Location recorded: Los Angeles Warehouse",
        "timestamp": (base_time + timedelta(days=3, hours=10, minutes=30)).strftime("%Y-%m-%d %H:%M:%S"),
        "source": "GPS",
        "latitude": 34.0522, "longitude": -118.2437, "location": "Los Angeles Warehouse",
    })

    # Save synthetic evidence as JSON file
    evidence_dir = settings.upload_dir / f"case_{case.id}"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    evidence_path = evidence_dir / "synthetic_evidence.json"
    evidence_path.write_text(json.dumps(records_raw, indent=2), encoding="utf-8")

    # Create evidence record via ingestion
    from .ingestion import ingest_evidence
    ev = ingest_evidence(db, case, evidence_path, "synthetic_evidence.json", owner.id, device.id)

    # mark synthetic
    ev.evidence_type = "synthetic"
    db.commit()

    append_event(db, "demo_dataset_generated", case_id=case.id, actor_id=owner.id,
                 target_type="case", target_id=case.case_id,
                 details={"size": size, "records": len(records_raw), "seed": seed})

    return {
        "case_id": case.case_id,
        "records": len(records_raw),
        "device_id": device.id,
        "evidence_id": ev.id,
        "ground_truth": {
            "anomalies_inserted": ["communication_frequency_spike (possible)", "unusual hours", "newly_observed_contact", "impossible_travel", "financial_reference_cluster"],
            "note": "Ground truth labels are approximate; detection quality should be measured against these.",
        },
    }

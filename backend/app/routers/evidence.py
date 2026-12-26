from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Evidence, EvidenceRecord, Case, Device
from ..deps import get_current_user
from ..services.ingestion import ingest_evidence
from ..services.hashing import sha256_file

settings = get_settings()
router = APIRouter()


@router.post("/cases/{case_id}/evidence/upload")
async def upload_evidence(case_id: str, file: UploadFile = File(...), device_id: int | None = Form(None),
                         user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    # size check
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "File exceeds upload limit")
    if len(data) == 0:
        raise HTTPException(400, "Empty file")

    case_dir = settings.upload_dir / f"case_{case.id}"
    case_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename or "upload").name
    # sanitize
    safe_name = safe_name.replace("..", "_")
    dest = case_dir / safe_name
    # avoid overwrite
    if dest.exists():
        stem = dest.stem
        suffix = dest.suffix
        i = 1
        while (case_dir / f"{stem}_{i}{suffix}").exists():
            i += 1
        dest = case_dir / f"{stem}_{i}{suffix}"
    dest.write_bytes(data)

    dev_id = device_id
    if dev_id is not None:
        dev = db.query(Device).filter(Device.id == dev_id, Device.case_id == case.id).first()
        if not dev:
            dev_id = None

    ev = ingest_evidence(db, case, dest, file.filename or dest.name, user.id, dev_id)
    return {
        "evidence_id": ev.id,
        "filename": ev.original_filename,
        "sha256": ev.file_hash,
        "size_bytes": ev.file_size,
        "format": ev.source_format,
        "status": ev.processing_status,
        "record_count": ev.record_count,
        "duplicate_of": ev.duplicate_of,
        "error": ev.processing_error,
    }


@router.get("/cases/{case_id}/evidence")
def list_evidence(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    evs = db.query(Evidence).filter(Evidence.case_id == case.id).all()
    out = []
    for e in evs:
        out.append({
            "id": e.id,
            "filename": e.original_filename,
            "file_type": e.mime_type,
            "file_size": e.file_size,
            "sha256": e.file_hash,
            "upload_timestamp": e.ingestion_timestamp.isoformat(),
            "uploader_id": e.uploader_id,
            "case_id": case.case_id,
            "integrity_status": "verified",
            "processing_status": e.processing_status,
            "processing_error": e.processing_error,
            "record_count": e.record_count,
            "source_format": e.source_format,
            "duplicate_of": e.duplicate_of,
        })
    return out


@router.get("/cases/{case_id}/evidence/{evidence_id}/verify")
def verify_evidence(case_id: str, evidence_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    e = db.query(Evidence).filter(Evidence.id == evidence_id, Evidence.case_id == case.id).first()
    if not e:
        raise HTTPException(404, "Evidence not found")
    try:
        current = sha256_file(e.stored_path)
    except FileNotFoundError:
        current = None
    intact = current == e.file_hash and current is not None
    from ..services.audit_service import append_event
    append_event(db, "integrity_verified", case_id=case.id, actor_id=user.id, target_type="evidence", target_id=e.id,
                details={"stored_hash": e.file_hash, "current_hash": current, "intact": intact})
    return {"evidence_id": e.id, "stored_hash": e.file_hash, "current_hash": current, "intact": intact}


@router.get("/cases/{case_id}/records")
def list_records(case_id: str, record_type: str | None = None, limit: int = 100, offset: int = 0,
                 user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    q = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case.id)
    if record_type:
        q = q.filter(EvidenceRecord.record_type == record_type)
    total = q.count()
    rows = q.order_by(EvidenceRecord.id).offset(offset).limit(limit).all()
    return {"total": total, "records": [
        {"id": r.id, "evidence_id": r.evidence_id, "record_type": r.record_type, "source": r.source,
         "sender": r.sender, "recipient": r.recipient, "content": r.content,
         "timestamp_utc": r.timestamp_utc.isoformat() if r.timestamp_utc else None,
         "entities": __import__("json").loads(r.entities_json or "[]")} for r in rows]}

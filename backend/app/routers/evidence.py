from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Evidence, EvidenceRecord, Device
from ..deps import get_current_user, require_write_access
from ..services.ingestion import ingest_evidence, plaintext_hash
from ..services.parsers import SUPPORTED_EXTENSIONS, detect_format
from ..services.audit_service import append_event

settings = get_settings()
router = APIRouter()


@router.post("/cases/{case_id}/evidence/upload")
async def upload_evidence(case_id: str, file: UploadFile = File(...), device_id: int | None = Form(None),
                         user=Depends(require_write_access), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "File exceeds upload limit")
    if len(data) == 0:
        raise HTTPException(400, "Empty file")

    case_dir = settings.upload_dir / f"case_{case.id}"
    case_dir.mkdir(parents=True, exist_ok=True)
    raw_name = Path(file.filename or "upload").name
    safe_name = "".join(ch if ch.isalnum() or ch in "._- " else "_" for ch in raw_name).strip() or "upload"
    safe_name = safe_name.replace("..", "_")
    dest = case_dir / safe_name
    if dest.exists():
        stem, suffix = dest.stem, dest.suffix
        i = 1
        while (case_dir / f"{stem}_{i}{suffix}").exists():
            i += 1
        dest = case_dir / f"{stem}_{i}{suffix}"
    dest.write_bytes(data)

    if dest.suffix.lower() not in SUPPORTED_EXTENSIONS:
        fmt = detect_format(dest)
        if fmt == "unknown":
            dest.unlink(missing_ok=True)
            raise HTTPException(415, "Unsupported evidence format. Supported: ZIP, CSV, JSON, XML, SQLite.")

    dev_id = device_id
    if dev_id is not None:
        dev = db.query(Device).filter(Device.id == dev_id, Device.case_id == case.id).first()
        if not dev:
            raise HTTPException(400, "Device does not belong to this case")

    ev = ingest_evidence(db, case, dest, raw_name, user.id, dev_id)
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
    evs = db.query(Evidence).filter(Evidence.case_id == case.id).order_by(Evidence.id).all()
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
            "device_id": e.device_id,
            "integrity_status": "not_verified",
            "processing_status": e.processing_status,
            "processing_error": e.processing_error,
            "record_count": e.record_count,
            "source_format": e.source_format,
            "duplicate_of": e.duplicate_of,
        })
    return out


def _get_evidence(case, evidence_id: int, db: Session) -> Evidence:
    e = db.query(Evidence).filter(Evidence.id == evidence_id, Evidence.case_id == case.id).first()
    if not e:
        raise HTTPException(404, "Evidence not found")
    return e


@router.get("/cases/{case_id}/evidence/{evidence_id}/verify")
def verify_evidence(case_id: str, evidence_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    e = _get_evidence(case, evidence_id, db)
    try:
        current = plaintext_hash(e.stored_path)
    except Exception:
        current = None
    intact = current == e.file_hash and current is not None
    append_event(db, "integrity_verified", case_id=case.id, actor_id=user.id, target_type="evidence", target_id=e.id,
                details={"stored_hash": e.file_hash, "current_hash": current, "intact": intact})
    return {"evidence_id": e.id, "stored_hash": e.file_hash, "current_hash": current, "intact": intact}


@router.get("/cases/{case_id}/evidence/{evidence_id}/download")
def download_evidence(case_id: str, evidence_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    from ..services.crypto_service import is_encrypted_file, read_plaintext
    case = get_case_or_404(case_id, user, db)
    e = _get_evidence(case, evidence_id, db)
    p = Path(e.stored_path)
    if not p.exists():
        raise HTTPException(404, "Evidence file missing")
    try:
        content = read_plaintext(p) if is_encrypted_file(p) else p.read_bytes()
    except Exception:
        raise HTTPException(409, "Evidence file cannot be decrypted. Check the encryption key or file integrity.")
    append_event(db, "evidence_downloaded", case_id=case.id, actor_id=user.id, target_type="evidence", target_id=e.id)
    safe = e.original_filename.replace('"', "")
    return Response(content=content, media_type="application/octet-stream",
                    headers={
                        "Content-Disposition": f'attachment; filename="{safe}"',
                        "X-Evidence-SHA256": e.file_hash,
                    })


@router.get("/cases/{case_id}/records")
def list_records(case_id: str, record_type: str | None = None, evidence_id: int | None = None,
                 limit: int = 100, offset: int = 0,
                 user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    limit = max(1, min(limit, 500))
    offset = max(0, offset)
    q = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case.id)
    if record_type:
        q = q.filter(EvidenceRecord.record_type == record_type)
    if evidence_id is not None:
        q = q.filter(EvidenceRecord.evidence_id == evidence_id)
    total = q.count()
    rows = q.order_by(EvidenceRecord.id).offset(offset).limit(limit).all()
    out = []
    for r in rows:
        try:
            loc = json.loads(r.location_json or "{}")
        except Exception:
            loc = {}
        out.append({
            "id": r.id, "evidence_id": r.evidence_id, "record_type": r.record_type, "source": r.source,
            "sender": r.sender, "recipient": r.recipient, "content": r.content,
            "normalized_content": r.normalized_content,
            "timestamp_original": r.timestamp_original,
            "timestamp_utc": r.timestamp_utc.isoformat() if r.timestamp_utc else None,
            "timezone": r.timezone,
            "location": loc,
            "source_locator": r.source_locator,
            "entities": json.loads(r.entities_json or "[]"),
        })
    return {"total": total, "limit": limit, "offset": offset, "records": out}

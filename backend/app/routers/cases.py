from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Case, Device, CaseNote, Bookmark, EvidenceRecord
from ..deps import get_current_user, require_write_access, get_case_or_404
from ..services.audit_service import append_event

router = APIRouter()


class CaseCreate(BaseModel):
    title: str = ""
    description: str = ""
    priority: str = "medium"
    case_id: str | None = None


class CaseUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    archived: bool | None = None


def _case_out(c: Case):
    return {
        "id": c.id,
        "case_id": c.case_id,
        "title": c.title,
        "description": c.description,
        "status": c.status,
        "priority": c.priority,
        "owner_id": c.owner_id,
        "archived": c.archived,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
        "device_count": len(c.devices),
        "evidence_count": len(c.evidence),
        "record_count": len(c.records),
    }


@router.get("/cases")
def list_cases(user=Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == "admin":
        cases = db.query(Case).order_by(Case.id.desc()).all()
    else:
        cases = db.query(Case).filter(Case.owner_id == user.id).order_by(Case.id.desc()).all()
    return [_case_out(c) for c in cases]


@router.post("/cases")
def create_case(req: CaseCreate, user=Depends(require_write_access), db: Session = Depends(get_db)):
    cid = (req.case_id or f"CASE-{uuid.uuid4().hex[:8].upper()}").strip()[:64]
    if not cid or "/" in cid or "\\" in cid:
        raise HTTPException(400, "Invalid case ID")
    if db.query(Case).filter(Case.case_id == cid).first():
        raise HTTPException(400, "Case ID already exists")
    if req.priority not in ("low", "medium", "high", "critical"):
        raise HTTPException(400, "Invalid priority")
    case = Case(case_id=cid, title=(req.title or cid)[:255], description=req.description, priority=req.priority, owner_id=user.id)
    db.add(case)
    db.commit()
    db.refresh(case)
    append_event(db, "case_created", case_id=case.id, actor_id=user.id, target_type="case", target_id=case.case_id, details={"title": case.title})
    return _case_out(case)


@router.get("/cases/{case_id}")
def get_case(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_case_or_404(case_id, user, db)
    return _case_out(c)


@router.put("/cases/{case_id}")
def update_case(case_id: str, req: CaseUpdate, user=Depends(require_write_access), db: Session = Depends(get_db)):
    c = get_case_or_404(case_id, user, db)
    if req.title is not None:
        c.title = req.title[:255]
    if req.description is not None:
        c.description = req.description
    if req.status is not None:
        if req.status not in ("open", "in_progress", "closed", "archived"):
            raise HTTPException(400, "Invalid status")
        c.status = req.status
    if req.priority is not None:
        if req.priority not in ("low", "medium", "high", "critical"):
            raise HTTPException(400, "Invalid priority")
        c.priority = req.priority
    if req.archived is not None:
        c.archived = req.archived
    db.commit()
    db.refresh(c)
    append_event(db, "case_updated", case_id=c.id, actor_id=user.id, target_type="case", target_id=c.case_id, details=req.model_dump(exclude_none=True))
    return _case_out(c)


@router.delete("/cases/{case_id}")
def archive_case(case_id: str, user=Depends(require_write_access), db: Session = Depends(get_db)):
    c = get_case_or_404(case_id, user, db)
    c.archived = True
    c.status = "archived"
    db.commit()
    append_event(db, "case_archived", case_id=c.id, actor_id=user.id, target_type="case", target_id=c.case_id)
    return {"archived": True}


@router.post("/cases/{case_id}/devices")
def add_device(case_id: str, name: str, device_type: str = "unknown", user=Depends(require_write_access), db: Session = Depends(get_db)):
    c = get_case_or_404(case_id, user, db)
    if not name.strip():
        raise HTTPException(400, "Device name is required")
    d = Device(case_id=c.id, name=name.strip()[:255], device_type=device_type[:64])
    db.add(d)
    db.commit()
    db.refresh(d)
    return {"id": d.id, "name": d.name, "device_type": d.device_type}


@router.get("/cases/{case_id}/devices")
def list_devices(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_case_or_404(case_id, user, db)
    return [{"id": d.id, "name": d.name, "device_type": d.device_type, "metadata": d.metadata_json} for d in c.devices]


@router.post("/cases/{case_id}/notes")
def add_note(case_id: str, content: str, user=Depends(require_write_access), db: Session = Depends(get_db)):
    c = get_case_or_404(case_id, user, db)
    if not content.strip():
        raise HTTPException(400, "Note content is required")
    n = CaseNote(case_id=c.id, user_id=user.id, content=content[:10000])
    db.add(n)
    db.commit()
    db.refresh(n)
    append_event(db, "note_added", case_id=c.id, actor_id=user.id, target_type="note", target_id=n.id)
    return {"id": n.id, "content": n.content, "created_at": n.created_at.isoformat(), "user_id": n.user_id, "annotation": True}


@router.get("/cases/{case_id}/notes")
def list_notes(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_case_or_404(case_id, user, db)
    return [{"id": n.id, "content": n.content, "user_id": n.user_id, "created_at": n.created_at.isoformat(), "annotation": True} for n in c.notes]


@router.post("/cases/{case_id}/bookmarks")
def add_bookmark(case_id: str, record_id: int, note: str = "", user=Depends(require_write_access), db: Session = Depends(get_db)):
    c = get_case_or_404(case_id, user, db)
    rec = db.query(EvidenceRecord).filter(EvidenceRecord.id == record_id, EvidenceRecord.case_id == c.id).first()
    if not rec:
        raise HTTPException(404, "Record not found in this case")
    b = Bookmark(case_id=c.id, record_id=record_id, user_id=user.id, note=note[:2000])
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"id": b.id, "record_id": record_id, "note": note, "annotation": True}


@router.get("/cases/{case_id}/bookmarks")
def list_bookmarks(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_case_or_404(case_id, user, db)
    return [{"id": b.id, "record_id": b.record_id, "note": b.note, "created_at": b.created_at.isoformat(), "annotation": True} for b in c.bookmarks]

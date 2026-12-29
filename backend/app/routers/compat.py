"""Backward-compatible aliases for legacy UFDR endpoints.

All endpoints enforce the same authentication and case authorization as the
primary API. They never fall back to another user's case.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_write_access, get_case_or_404
from ..services.search_service import search_records

router = APIRouter()


@router.get("/health")
def root_health():
    from .health import health
    return health()


@router.post("/upload")
async def legacy_upload(file: UploadFile = File(...), case_id: str = Form(""), user=Depends(require_write_access), db: Session = Depends(get_db)):
    from .evidence import upload_evidence
    if not case_id:
        raise HTTPException(400, "case_id is required")
    return await upload_evidence(case_id, file, None, user, db)


@router.post("/query")
def legacy_query(payload: dict, user=Depends(get_current_user), db: Session = Depends(get_db)):
    case_id = str(payload.get("case_id") or "")
    if not case_id:
        raise HTTPException(400, "case_id is required")
    case = get_case_or_404(case_id, user, db)
    return search_records(db, case.id, payload.get("query") or payload.get("q"))


@router.get("/query/history/{case_id}")
def legacy_query_history(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    get_case_or_404(case_id, user, db)
    return {"case_id": case_id, "history": [], "note": "Query history is not persisted in this version."}


@router.get("/analyze/entities/{case_id}")
def legacy_entities(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from .entities import list_entities
    return list_entities(case_id, None, None, user, db)


@router.get("/analyze/patterns")
def legacy_patterns(user=Depends(get_current_user)):
    return {"patterns": [], "note": "Use /api/cases/{case_id}/anomalies for pattern analysis."}


@router.get("/relationships/{case_id}")
def legacy_relationships(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from .graph import graph
    return graph(case_id, None, None, None, user, db)


@router.post("/generate-report")
def legacy_generate_report(payload: dict, user=Depends(require_write_access), db: Session = Depends(get_db)):
    from .reports import create_report, ReportRequest
    req = ReportRequest(case_id=str(payload.get("case_id", "")), report_type=payload.get("report_type", "investigation"), format=payload.get("format", "pdf"))
    return create_report(req.case_id, req, user, db)

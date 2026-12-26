"""Backward-compatible aliases for legacy UFDR endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile, Form
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..services.search_service import search_records

router = APIRouter()

@router.get("/health")
def root_health():
    from .health import health
    return health()


@router.post("/upload")
async def legacy_upload(file: UploadFile = File(...), case_id: str = Form("DEMO"), user=Depends(get_current_user), db: Session = Depends(get_db)):
    from .evidence import upload_evidence
    return await upload_evidence(case_id, file, None, user, db)


@router.post("/query")
def legacy_query(payload: dict, user=Depends(get_current_user), db: Session = Depends(get_db)):
    case_id = payload.get("case_id", "")
    # resolve case
    from ..models import Case
    case = db.query(Case).filter(Case.case_id == case_id).first()
    if not case:
        # use first owned case
        case = db.query(Case).filter(Case.owner_id == user.id).first()
    if not case:
        return {"results": [], "error": "no case"}
    res = search_records(db, case.id, payload.get("query") or payload.get("q"))
    return res


@router.get("/query/history/{case_id}")
def legacy_query_history(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    return {"case_id": case_id, "note": "History managed client-side"}


@router.get("/analyze/entities/{case_id}")
def legacy_entities(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from .entities import list_entities
    return list_entities(case_id, None, None, user, db)


@router.get("/analyze/patterns")
def legacy_patterns(user=Depends(get_current_user), db: Session = Depends(get_db)):
    return {"patterns": []}


@router.get("/relationships/{case_id}")
def legacy_relationships(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from .graph import graph
    return graph(case_id, None, None, None, user, db)


@router.post("/generate-report")
def legacy_generate_report(payload: dict, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from .reports import create_report, ReportRequest
    req = ReportRequest(case_id=payload.get("case_id", ""), report_type=payload.get("report_type", "investigation"), format=payload.get("format", "pdf"))
    return create_report(req.case_id, req, user, db)

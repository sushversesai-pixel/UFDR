from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_write_access, get_case_or_404
from ..services.search_service import search_records, ai_mode
from ..services.embedding_service import rebuild_index

router = APIRouter()


@router.get("/cases/{case_id}/search")
def search(case_id: str, q: str | None = None, record_type: str | None = None, source: str | None = None,
           sender: str | None = None, recipient: str | None = None, entity: str | None = None,
           date_from: str | None = None, date_to: str | None = None, evidence_id: int | None = None,
           limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
           user=Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_or_404(case_id, user, db)
    return search_records(db, case.id, q, record_type, source, sender, recipient, entity,
                          date_from, date_to, evidence_id, limit, offset)


@router.post("/cases/{case_id}/search/rebuild-index")
def rebuild(case_id: str, user=Depends(require_write_access), db: Session = Depends(get_db)):
    case = get_case_or_404(case_id, user, db)
    return rebuild_index(db, case.id)


@router.get("/search/ai-mode")
def ai_mode_endpoint():
    return {"mode": ai_mode()}

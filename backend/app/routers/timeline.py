from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..services.timeline_service import build_timeline

router = APIRouter()


@router.get("/cases/{case_id}/timeline")
def timeline(case_id: str, date_from: str | None = None, date_to: str | None = None,
             record_type: str | None = None, search: str | None = None,
             user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    rts = [record_type] if record_type else None
    return build_timeline(db, case.id, date_from, date_to, rts, None, search)

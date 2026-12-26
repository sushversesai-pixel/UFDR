from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..services.graph_service import build_graph

router = APIRouter()


@router.get("/cases/{case_id}/graph")
def graph(case_id: str, date_from: str | None = None, date_to: str | None = None, entity: str | None = None,
          user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    return build_graph(db, case.id, date_from, date_to, entity)

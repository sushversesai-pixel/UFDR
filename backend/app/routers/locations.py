from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_case_or_404
from ..services.location_service import get_locations

router = APIRouter()


@router.get("/cases/{case_id}/locations")
def locations(case_id: str, date_from: str | None = None, date_to: str | None = None,
              device_id: int | None = None, source: str | None = None,
              user=Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_or_404(case_id, user, db)
    return get_locations(db, case.id, date_from, date_to, device_id, source)

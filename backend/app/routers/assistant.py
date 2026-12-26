from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..services.assistant_service import answer

router = APIRouter()


class AskRequest(BaseModel):
    question: str
    history: list[dict] | None = None


@router.post("/cases/{case_id}/assistant/ask")
def ask(case_id: str, req: AskRequest, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    return answer(db, case.id, req.question, req.history)


@router.get("/cases/{case_id}/assistant/history")
def history(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..deps import get_case_or_404
    case = get_case_or_404(case_id, user, db)
    return {"case_id": case.case_id, "note": "Conversation history is managed client-side for this version."}

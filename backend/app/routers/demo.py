from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user, require_write_access
from ..services.synthetic_data import generate_case
from ..services.search_service import ai_mode

settings = get_settings()
router = APIRouter()


class DemoGenerateRequest(BaseModel):
    size: str = "small"
    seed: int = 42


@router.post("/demo/generate")
def generate_demo(req: DemoGenerateRequest, user=Depends(require_write_access), db: Session = Depends(get_db)):
    if settings.demo_mode and user.role != "admin":
        raise HTTPException(403, "Demo generation is restricted to administrators in demo mode")
    size = req.size if req.size in ("small", "medium", "large") else "small"
    if size == "large" and settings.demo_mode:
        raise HTTPException(403, "Large dataset generation is disabled in demo mode")
    seed = max(0, min(int(req.seed), 2**31 - 1))
    return generate_case(db, user, size=size, seed=seed)


@router.get("/demo/status")
def demo_status():
    return {
        "demo_mode": settings.demo_mode,
        "lightweight_mode": settings.lightweight_mode,
        "ai_mode": ai_mode(),
        "environment": settings.environment,
        "encryption_at_rest": settings.encrypt_evidence_at_rest,
        "note": "Demo datasets are synthetic and fictional.",
    }


@router.get("/demo/cases")
def demo_cases(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from ..models import Case
    if user.role == "admin":
        cases = db.query(Case).filter(Case.case_id.like("DEMO-%") | Case.case_id.like("PUBLIC-%")).all()
    else:
        cases = db.query(Case).filter(Case.owner_id == user.id, Case.case_id.like("DEMO-%") | Case.case_id.like("PUBLIC-%")).all()
    return [{"case_id": c.case_id, "title": c.title, "synthetic": True} for c in cases]

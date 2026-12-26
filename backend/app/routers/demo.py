from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..services.synthetic_data import generate_case

settings = get_settings()
router = APIRouter()


class DemoGenerateRequest(BaseModel):
    size: str = "small"
    seed: int = 42


@router.post("/demo/generate")
def generate_demo(req: DemoGenerateRequest, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if settings.demo_mode:
        # in demo mode, only admin can generate
        if user.role != "admin":
            raise HTTPException(403, "Demo generation restricted")
    size = req.size if req.size in ("small", "medium", "large") else "small"
    result = generate_case(db, user, size=size, seed=req.seed)
    return result


@router.get("/demo/status")
def demo_status():
    return {"demo_mode": settings.demo_mode, "lightweight_mode": settings.lightweight_mode, "ai_mode": "semantic" if False else "auto"}

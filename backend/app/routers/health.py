from __future__ import annotations

from fastapi import APIRouter

from ..config import get_settings

router = APIRouter()


@router.get("/health")
def health():
    s = get_settings()
    return {"status": "ok", "app": s.app_name, "version": s.app_version, "environment": s.environment}


@router.get("/ready")
def ready():
    return {"ready": True}

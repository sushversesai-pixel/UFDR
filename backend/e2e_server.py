"""Isolated server launcher for Playwright end-to-end tests.

Uses a temporary database/upload/vector directory and synthetic data only.
Usage: python e2e_server.py  (run from the backend directory)
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="ufdr_e2e_"))
os.environ.setdefault("UFDR_DATA_DIR", str(_TMP / "data"))
os.environ.setdefault("UFDR_UPLOAD_DIR", str(_TMP / "uploads"))
os.environ.setdefault("UFDR_VECTOR_DIR", str(_TMP / "vectors"))
os.environ.setdefault("UFDR_ENV", "local")
os.environ.setdefault("UFDR_JWT_SECRET", "e2e-secret-value-that-is-long-enough-for-tests-123456")
os.environ.setdefault("UFDR_ADMIN_EMAIL", "admin@ufdr.local")
os.environ.setdefault("UFDR_ADMIN_PASSWORD", "E2eAdmin!2026")
os.environ.setdefault("UFDR_DEMO_MODE", "true")
os.environ.setdefault("UFDR_VISITOR_EMAIL", "visitor@demo.local")
os.environ.setdefault("UFDR_VISITOR_PASSWORD", "VisitorDemo!2026")
os.environ.setdefault("UFDR_ALLOW_SELF_REGISTRATION", "false")
os.environ.setdefault("UFDR_LIGHTWEIGHT_MODE", "true")
os.environ.setdefault("UFDR_RATE_LIMIT_PER_MINUTE", "100000")
os.environ.setdefault("UFDR_LOGIN_RATE_LIMIT_PER_MINUTE", "100000")
os.environ.setdefault("UFDR_OLLAMA_URL", "")
os.environ.setdefault("UFDR_FRONTEND_DIR", str(Path(__file__).resolve().parent.parent / "dist"))

if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("UFDR_E2E_PORT", "8011"))
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="warning")

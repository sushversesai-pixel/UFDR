"""FastAPI application entry point for UFDR Sentinel."""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .database import init_db
from .routers import (
    auth,
    cases,
    evidence,
    search,
    entities,
    anomalies,
    timeline,
    graph,
    locations,
    reports,
    audit,
    demo,
    health,
    users,
    assistant,
    compat,
    system,
)

settings = get_settings()
logger = logging.getLogger("ufdr")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

# Simple in-memory rate limiter (per process). Not shared across workers.
_buckets: dict[str, deque] = defaultdict(deque)


def _rate_ok(key: str, limit: int, window: int = 60) -> bool:
    now = time.time()
    q = _buckets[key]
    while q and q[0] < now - window:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_runtime()
    init_db()
    from .services.bootstrap import ensure_first_admin, ensure_demo_visitor
    ensure_first_admin()
    ensure_demo_visitor()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="UFDR Sentinel - Digital Forensic Investigation & Evidence Intelligence Platform",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client = request.client.host if request.client else "unknown"
    path = request.url.path
    if path.startswith("/api/auth/login"):
        limit = settings.login_rate_limit_per_minute
    elif settings.demo_mode and path.startswith("/api/cases/") and "/assistant" in path:
        limit = max(20, settings.rate_limit_per_minute // 4)
    else:
        limit = settings.rate_limit_per_minute
    scope = "/".join(path.split("/")[:3]) if path.startswith("/api") else "static"
    if not _rate_ok(f"{client}:{scope}", limit):
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
    # Reject over-sized request bodies before buffering them.
    try:
        length = int(request.headers.get("content-length") or 0)
    except ValueError:
        length = 0
    max_body = settings.max_upload_bytes + 1024 * 1024
    if length > max_body:
        return JSONResponse(status_code=413, content={"detail": "Request body exceeds limit"})
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; "
        "object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    if settings.is_public:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


prefix = "/api"
app.include_router(health.router, prefix=prefix, tags=["health"])
app.include_router(auth.router, prefix=prefix, tags=["auth"])
app.include_router(users.router, prefix=prefix, tags=["users"])
app.include_router(system.router, prefix=prefix, tags=["system"])
app.include_router(cases.router, prefix=prefix, tags=["cases"])
app.include_router(evidence.router, prefix=prefix, tags=["evidence"])
app.include_router(search.router, prefix=prefix, tags=["search"])
app.include_router(entities.router, prefix=prefix, tags=["entities"])
app.include_router(anomalies.router, prefix=prefix, tags=["anomalies"])
app.include_router(timeline.router, prefix=prefix, tags=["timeline"])
app.include_router(graph.router, prefix=prefix, tags=["graph"])
app.include_router(locations.router, prefix=prefix, tags=["locations"])
app.include_router(reports.router, prefix=prefix, tags=["reports"])
app.include_router(audit.router, prefix=prefix, tags=["audit"])
app.include_router(assistant.router, prefix=prefix, tags=["assistant"])
app.include_router(demo.router, prefix=prefix, tags=["demo"])
app.include_router(compat.router, tags=["compat"])

# Optional single-service deployment: serve the compiled React app from FastAPI.
_frontend = Path(settings.frontend_dir)
if (_frontend / "index.html").exists():
    assets_dir = _frontend / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith("api") or full_path.startswith("docs"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = (_frontend / full_path).resolve()
        try:
            candidate.relative_to(_frontend.resolve())
        except ValueError:
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_frontend / "index.html"))

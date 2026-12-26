"""FastAPI application entry point for UFDR Sentinel."""
from __future__ import annotations

import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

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
)

settings = get_settings()

# Simple in-memory rate limiter (per process).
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
    init_db()
    from .services.bootstrap import ensure_first_admin
    ensure_first_admin()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="UFDR Sentinel - AI-Powered Digital Forensic Investigation & Evidence Intelligence Platform",
    lifespan=lifespan,
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Identify client
    client = request.client.host if request.client else "unknown"
    path = request.url.path
    if path.startswith("/api/auth/login"):
        limit = settings.login_rate_limit_per_minute
    else:
        limit = settings.rate_limit_per_minute
    if not _rate_ok(f"{client}:{path.split('/')[2] if len(path.split('/'))>2 else path}", limit):
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response


prefix = "/api"
app.include_router(health.router, prefix=prefix, tags=["health"])
app.include_router(auth.router, prefix=prefix, tags=["auth"])
app.include_router(users.router, prefix=prefix, tags=["users"])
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

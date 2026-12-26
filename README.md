# UFDR Sentinel

**UFDR Sentinel — AI-Powered Digital Forensic Investigation & Evidence Intelligence Platform**

Tagline: From raw digital evidence to traceable investigative intelligence.

## Overview

UFDR Sentinel is a full-stack digital forensic investigation platform. It ingests authorized forensic exports, normalizes evidence, verifies integrity, and provides hybrid search, entity extraction, anomaly detection, timeline and graph analysis, location intelligence, audit trails, and report generation. All analysis runs locally with zero mandatory cost.

## Architecture

- Backend: FastAPI (Python 3.11), SQLAlchemy, SQLite (default), JWT auth.
- Frontend: React + TypeScript + Vite.
- AI/ML: sentence-transformers (optional), scikit-learn, NetworkX, FAISS CPU (optional).
- Storage: local files + SQLite. No external services required.

## Features

- Case management with case-level isolation.
- Secure evidence ingestion (ZIP, CSV, JSON, XML, SQLite) with ZIP bomb/path traversal protection.
- SHA-256 hashing and integrity verification.
- Unified evidence model with normalized records.
- Hybrid keyword + semantic search with metadata filters.
- Named entity extraction (regex + optional spaCy).
- Anomaly detection (z-score, IQR, Isolation Forest, frequency).
- Interactive timeline and relationship graph.
- Location intelligence with impossible-travel flags.
- Evidence vault and hash-linked audit trail.
- Report generation (PDF, DOCX, JSON, CSV).
- Authentication and RBAC (admin, investigator, analyst).
- Synthetic dataset generator and guided demo.

## Installation (Windows)

### Backend

```bash
cd backend
python -m pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Default admin: `admin@ufdr.local` / `ChangeMe!2026` (change via env vars).

### Frontend

```bash
npm install
npm run dev
```

Open http://127.0.0.1:5173

## Guided Demo

1. Log in.
2. Open "Guided Demo" and click "Start Guided Demo".
3. The demo generates a synthetic case and runs the full workflow.

## API

OpenAPI docs: http://127.0.0.1:8000/docs

## Testing

```bash
cd backend
python -m pytest tests/ -q
```

Frontend build:

```bash
npm run build
```

## Security

See SECURITY.md. Threat model and limitations documented.

## Limitations

- spaCy may be unavailable in some Windows environments due to DLL restrictions; regex-based extraction remains active.
- Semantic search requires downloading the embedding model on first run (optional; lightweight mode disables it).
- No paid services required.

## License

MIT

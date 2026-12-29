# Architecture

UFDR Sentinel is a two-tier local application. FastAPI serves the JSON API and, optionally, the compiled React single-page app. SQLite stores metadata, normalized records, entities, anomalies, and audit events. Evidence files and reports stay on the local filesystem.

## Components

```
Browser (React + TypeScript)
   |  fetch /api/*  (JWT bearer)
   v
FastAPI (backend/app)
   |- main.py            security headers, rate limit, body cap, SPA serving
   |- config.py          environment settings, non-local validation
   |- security.py        bcrypt hashing, JWT encode/decode, password policy, roles
   |- deps.py            current user, role checks, case ownership
   |- routers/           auth, users, system, cases, evidence, search, entities,
   |                     anomalies, timeline, graph, locations, reports, audit,
   |                     assistant, demo, compat, health
   |- services/          ingestion, parsers, hashing, crypto, entity, search,
   |                     embedding (optional), anomaly, timeline, graph,
   |                     location, assistant, audit, report, synthetic_data
   `- database.py        SQLAlchemy engine/session (SQLite by default)
```

## Data flow

1. **Upload** (`POST /api/cases/{case_id}/evidence/upload`): authenticated writer uploads a file. The router enforces size limit, sanitizes the filename, checks the format, stores the bytes, and calls `ingest_evidence`.
2. **Ingestion**: computes plaintext SHA-256, optionally encrypts the stored file, parses the file into raw rows (`parsers.py`), normalizes each row into an `EvidenceRecord` (`ingestion.py`), extracts entities and links them, then rebuilds the case search index.
3. **Analysis**: search, entities, anomalies, timeline, graph, and locations read from the database for one owned case. Deterministic, no network calls.
4. **Assistant**: interprets the question into filters, retrieves records through `search_service`, strips instruction-like text from snippets, builds citations, and optionally asks a local Ollama model for a summary.
5. **Reports**: `report_service` reads the same case data, includes evidence hashes, record references, confirmed anomalies, annotations, and audit chain status, then writes the file to `<data_dir>/reports` and records its SHA-256.
6. **Audit**: `audit_service.append_event` writes a hash-linked event row. `verify_chain` recomputes the chain.
7. **Demo**: `synthetic_data.generate_case` creates a deterministic, fictional JSON evidence file and ingests it through the normal pipeline.

## Storage layout

All paths are configurable with environment variables. Defaults are relative to `backend/`:

| Path | Contents |
| --- | --- |
| `data/ufdr_sentinel.db` | SQLite database |
| `data/reports/` | Generated reports |
| `data/.jwt_secret` / `initial_admin_credentials.txt` / `.evidence_key` | Local secrets; gitignored |
| `uploads/case_<id>/` | Stored evidence files |
| `vector_index/` | Optional semantic index files |

Nothing in these paths is committed to Git.

## Roles

| Role | Read own cases | Write own cases | Read all cases | Manage users | System status |
| --- | --- | --- | --- | --- | --- |
| `visitor` | Yes | No | No | No | No |
| `analyst` | Yes | Yes | No | No | No |
| `investigator` | Yes | Yes | No | No | No |
| `admin` | Yes | Yes | Yes | Yes | Yes |

Role rank is read from the database on each request, so changes apply immediately. Admin is the only role that can list all cases and manage users.

## Optional AI components

| Component | When active | Fallback |
| --- | --- | --- |
| sentence-transformers + FAISS | `UFDR_LIGHTWEIGHT_MODE=false` and model load succeeds | keyword-only search (`ai_mode=keyword-only`) |
| scikit-learn Isolation Forest | package loads | numpy z-score anomaly scoring |
| spaCy NER | package and `en_core_web_sm` load | regex plus capitalized-word heuristic |
| Ollama summary | `UFDR_OLLAMA_URL` set and reachable | deterministic template summary |

The app is fully functional in lightweight mode. Heavy optional packages are in `requirements.txt`; the minimal runtime is `requirements-core.txt`.

## Frontend structure

- `src/api.ts` — typed fetch client, auth-expired event, authenticated downloads.
- `src/types.ts` — shared response types.
- `src/components/Header.tsx` — page title, assistant drawer (case selector, citations), recent audit events.
- `src/components/Sidebar.tsx` — role-aware navigation.
- `src/pages/*` — one page per workspace. The location page uses an offline SVG equirectangular projection and makes no external map requests.

## Deployment shapes

1. **Local development**: Vite dev server on `127.0.0.1:5173`, FastAPI on `127.0.0.1:8000`, CORS allows the dev origin.
2. **Single service**: `npm run build` then FastAPI serves `dist/` with `UFDR_FRONTEND_DIR` and CSP `connect-src 'self'`.
3. **Container**: multi-stage Dockerfile builds the frontend and copies it and the backend into one Python image.

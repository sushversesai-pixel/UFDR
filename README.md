# UFDR Sentinel

[![Release](https://img.shields.io/github/v/release/sushversesai-pixel/UFDR)](https://github.com/sushversesai-pixel/UFDR/releases/tag/v2.0.0)
[![CI](https://github.com/sushversesai-pixel/UFDR/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/sushversesai-pixel/UFDR/actions/workflows/ci.yml)

Local-first forensic analysis workspace for authorized UFDR exports and other digital evidence.

UFDR Sentinel ingests evidence files (ZIP, CSV, JSON, XML, SQLite), stores them with SHA-256 hashes, builds a searchable record index, and gives investigators traceable search, entity, timeline, graph, anomaly, location, audit, and report tools. It runs on a Windows laptop with no paid APIs and no GPU.

> All analysis output is investigative lead material. It is not proof of guilt and not a legal conclusion.

## What works (verified)

These items were run and observed in this repository (see `docs/EVALUATION.md` for the benchmark record):

- **Auth and roles**: JWT login, bcrypt hashing, roles `admin`, `investigator`, `analyst`, `visitor`. Visitor accounts are read-only. No default password is shipped.
- **Case isolation**: every case endpoint checks ownership. A user cannot read another user's case. The legacy `/query` endpoint also requires an owned case.
- **Ingestion**: upload ZIP, CSV, JSON, XML, SQLite. Streamed upload size cap, ZIP traversal and symlink rejection, extraction size/entry/ratio limits, nested archive depth limit, defusedxml XML parsing, read-only immutable SQLite open.
- **Integrity**: SHA-256 on the plaintext file. `Verify` recomputes the hash and reports intact or mismatch. Optional Fernet encryption at rest (`UFDR_ENCRYPT_EVIDENCE_AT_REST=true`) is tested: encrypted round trip, hash preserved, temporary plaintext cleanup, wrong key and corrupt ciphertext (HTTP 409 on download), generated key file reuse, and plaintext mode.
- **Search**: keyword coverage and phrase scoring with metadata filters. Optional hybrid semantic search (0.55 semantic + 0.45 keyword) when lightweight mode is off and the embedding model loads. Verified locally with the cached `all-MiniLM-L6-v2` model; see `docs/EVALUATION.md` for the hybrid run.
- **Entities**: regex extraction (email, phone, URL, IP, financial, date) plus optional spaCy or a lightweight capitalization heuristic, with normalization and de-duplication.
- **Anomalies**: statistical and frequency checks with score components, evidence links, and stated limits. sklearn Isolation Forest is optional; numpy fallback is used when sklearn is unavailable. Both paths are tested on this machine (Isolation Forest scores are deterministic).
- **Timeline**: UTC ordering with `verified_timezone` / `assumed_utc` labels and count of unparsed timestamps.
- **Locations**: offline SVG map workspace (no external map requests), device/source/date filters, haversine transitions, impossible-travel flags with evidence references and methodology.
- **Graph**: contacts, entities, co-occurrence edges, degree centrality, communities.
- **Assistant**: deterministic evidence-grounded retrieval with citations (record ID, evidence ID, source locator), insufficient-evidence response, and prompt-injection pattern removal and flagging. Optional Ollama integration is code-complete but was not tested with a live model.
- **Audit**: hash-linked event chain, case-scoped events, chain verification (`/api/audit/verify`).
- **Reports**: PDF, DOCX, JSON, CSV with evidence inventory, hashes, record references, confirmed anomalies separated from analyst annotations, and audit chain summary.
- **Demo**: synthetic dataset generator (`DEMO-<seed>-<size>`), read-only `visitor` role in demo mode with a `PUBLIC-DEMO` synthetic case.
- **Tests**: `cd backend && python -m pytest tests/ -q` → 94 passed, 1 skipped (the semantic test is skipped unless `UFDR_TEST_SEMANTIC=1`; with the model cached, that test passes).
- **Browser E2E**: Playwright workflow test (25-step investigation flow plus RBAC and responsive checks) and screenshot capture pass against a real backend server with synthetic data.
- **Frontend**: `npm run build` passes. `npm run lint` passes with 0 errors and warnings for existing `any` types and data-loading effects. `npm audit` reports 0 vulnerabilities after `npm audit fix`.

## What is not implemented or not verified

- The free Render demo is a synthetic-data showcase only. It sleeps when idle, has an ephemeral disk, and uses single-process in-memory rate limits. It is not a production forensic service. See the public demonstration section below.
- Two-factor authentication, API keys, session management, user deletion, and notification preferences are not implemented. The Settings page labels them as unavailable.
- Semantic search depends on a model download and local libraries. It works locally with the cached model, but hybrid search did not improve the small labelled query set in the benchmark. Lightweight mode is the default for demo and tests.
- Local Docker build was not run because the Docker daemon was not running on this machine. The GitHub Actions Docker job builds the image and runs a smoke test.
- The audit chain is a local tamper-evident mechanism. A privileged actor with database access can rebuild it, and it is not a legal chain-of-custody system.
- The assistant is not a general LLM and does not make conclusions. It retrieves and cites records. Optional Ollama use was not tested with a live model.
- Encryption at rest covers stored evidence files only. SQLite records, entities, and reports stay plaintext. Key rotation is not implemented.

## Public demonstration (Render free plan)

Live URL: **https://ufdr-sentinel-demo.onrender.com** (free Render Docker web service from `render.yaml`).

Status on 2026-12-30: deployed and verified with 44 live checks: HTTPS, security headers (HSTS, CSP, `X-Frame-Options`, `X-Content-Type-Options`), frontend and JS asset load, `/health` version 2.0.0 in public mode, `demo_mode=true`, self-registration blocked (403), wrong and empty logins rejected, private API routes return 401 without a token, visitor login and role, visitor sees only the `PUBLIC-DEMO` case (76 synthetic records), visitor read access to evidence, search, timeline, graph, assistant, reports, audit, notes, bookmarks, and devices, non-demo case blocked (404), and 13 visitor write actions blocked (403).

The service sleeps when idle, so the first request can take up to about 50 seconds. The free disk is ephemeral: the synthetic demo case and any data reset on each start or redeploy. The visitor password is set by the owner and is not in this repository.

Local investigation mode and public demonstration mode are different:

- **Local investigation mode** (`UFDR_ENV=local`): the full workspace for your own authorized evidence on `127.0.0.1`. Data stays on your machine.
- **Public demonstration mode** (`UFDR_ENV=public`, `UFDR_DEMO_MODE=true`, `UFDR_LIGHTWEIGHT_MODE=true`): synthetic data only, read-only visitor account `visitor@demo.local`, self-registration off, visitors cannot upload, delete, change settings, manage users, or open other users' cases. Rate limits apply. The admin password is set in the Render dashboard and is not published. The free instance sleeps when idle and has an ephemeral disk, so the synthetic demo case is recreated on each start.

The visitor password is set by the owner in Render as `UFDR_VISITOR_PASSWORD`. It is not stored in the repository. Ask the owner for the demo login if you need it. The admin login is for maintenance only and its password is never published.

## Stack

- Backend: FastAPI 0.111, SQLAlchemy 2, SQLite, python-jose, passlib/bcrypt, NetworkX, ReportLab, python-docx, defusedxml.
- Frontend: React 19, TypeScript, Vite, React Router, lucide-react, react-force-graph-2d.
- Optional: sentence-transformers + FAISS (semantic search), scikit-learn (Isolation Forest), spaCy (NER), Ollama (local summary).
- Storage: local files and SQLite. No cloud service is required.

## Quick start (Windows, zero cost)

### 1. Backend

```bat
cd backend
python -m pip install -r requirements-core.txt
```

For the full optional AI stack use `requirements.txt` instead.

Start with lightweight mode (keyword-only retrieval, no model download):

```bat
set UFDR_LIGHTWEIGHT_MODE=true
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On first start, no password is preset. Either set `UFDR_ADMIN_PASSWORD` (10+ characters, upper case, lower case, digit) before start, or read the generated one-time password from `backend/data/initial_admin_credentials.txt`. Delete that file after the first login and change the password in Settings.

Or run `start-backend.bat` from the repo root. On Windows PowerShell you can also use `setup.ps1` (creates `.venv`, installs core dependencies, builds the frontend), `start.ps1` (starts the single-service app on 127.0.0.1:8000), and `stop.ps1` (stops the uvicorn process on the port only when it matches app.main).

### 2. Frontend

Development (two servers):

```bat
npm install
npm run dev
```

Open http://127.0.0.1:5173.

Single service (FastAPI serves the built app at http://127.0.0.1:8000):

```bat
npm run build
cd backend
set UFDR_LIGHTWEIGHT_MODE=true
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`UFDR_FRONTEND_DIR` defaults to `../dist` from `backend/`.

### 3. Guided Demo

Log in, open **Guided Demo**, and click **Start Guided Demo**. It calls the real backend on a synthetic case and shows each step. The default admin can also open `/demo` after creating or generating a case.

## Configuration

All settings are environment variables. See `backend/.env.example`. Key values:

| Variable | Default | Notes |
| --- | --- | --- |
| `UFDR_ENV` | `local` | `production`/`public`/`demo` enforce JWT secret, no localhost CORS in production, and required admin/visitor passwords |
| `UFDR_JWT_SECRET` | empty | Required (32+ chars) in non-local modes |
| `UFDR_ADMIN_PASSWORD` | empty | Required in non-local modes; locally a random one is written to `initial_admin_credentials.txt` |
| `UFDR_ALLOW_SELF_REGISTRATION` | `false` | Off by default |
| `UFDR_LIGHTWEIGHT_MODE` | `false` | `true` disables embedding model and uses keyword-only retrieval |
| `UFDR_DEMO_MODE` | `false` | Creates the read-only `visitor` account and demo case; restricts demo generation to admins |
| `UFDR_ENCRYPT_EVIDENCE_AT_REST` | `false` | Optional Fernet encryption of stored evidence files |
| `UFDR_OLLAMA_URL` | empty | Optional local Ollama endpoint; empty uses deterministic summaries |
| `UFDR_MAX_UPLOAD_BYTES` | 104857600 | Upload cap |
| `UFDR_RATE_LIMIT_PER_MINUTE` | 240 | Per process, per client |

## API

- OpenAPI: http://127.0.0.1:8000/api/docs
- Health: `GET /health`
- Main API is under `/api`.
- Legacy endpoints (`/upload`, `/query`, `/query/history/{case_id}`, `/analyze/entities/{case_id}`, `/relationships/{case_id}`, `/generate-report`) require authentication and case ownership. `/query` now requires `case_id`.

## Screenshots

These screenshots were captured by the Playwright script `e2e/visuals.spec.ts` against the real backend and built frontend, using synthetic data only.

| Screen | Image |
| --- | --- |
| Dashboard | `docs/assets/screenshots/01-dashboard.png` |
| Case workspace | `docs/assets/screenshots/02-case-workspace.png` |
| Evidence explorer | `docs/assets/screenshots/03-evidence-explorer.png` |
| Evidence vault (hash verified) | `docs/assets/screenshots/04-evidence-vault.png` |
| Assistant with citations | `docs/assets/screenshots/05-ai-assistant-citations.png` |
| Timeline | `docs/assets/screenshots/06-timeline.png` |
| Relationship graph | `docs/assets/screenshots/07-relationship-graph.png` |
| Anomaly analysis | `docs/assets/screenshots/08-anomaly-analysis.png` |
| Location intelligence | `docs/assets/screenshots/09-location-intelligence.png` |
| Report generation | `docs/assets/screenshots/10-report-generation.png` |
| Audit chain | `docs/assets/screenshots/11-audit-chain.png` |

![Dashboard](docs/assets/screenshots/01-dashboard.png)

## Tests and evaluation

```bash
cd backend
python -m pytest tests/ -q
```

Optional semantic test (requires the cached model and working FAISS):

```bash
set UFDR_TEST_SEMANTIC=1
set HF_HUB_OFFLINE=1
python -m pytest tests/test_analysis.py -q
```

Benchmark (synthetic data, isolated temporary database):

```bash
cd backend
python evaluation/run_benchmark.py --mode lightweight --out evaluation/results_lightweight.json
python evaluation/run_benchmark.py --mode hybrid --out evaluation/results_hybrid.json
```

Actual results and method: `docs/EVALUATION.md`.

Frontend checks and browser tests:

```bash
npm run lint
npm run build
npx playwright install chromium   # CI only; local runs use installed Chrome
set PW_CHANNEL=chrome             # local only
npx playwright test e2e/workflow.spec.ts
npx playwright test e2e/visuals.spec.ts
```

## Documentation

- `docs/ARCHITECTURE.md` — components, data flow, storage
- `docs/THREAT_MODEL.md` — assets, threats, mitigations, limits
- `docs/FORENSIC_INTEGRITY.md` — hashing, encryption, audit chain, report traceability
- `docs/EVALUATION.md` — benchmark method and measured results
- `docs/PARSER_COMPATIBILITY.md` — accepted formats and field mapping
- `docs/DEMO_GUIDE.md` — five-minute demo script
- `docs/DEPLOYMENT.md` — local, container, and public demo options
- `docs/TROUBLESHOOTING.md` — common Windows issues
- `docs/PORTFOLIO_INTERVIEW.md` — portfolio summary, resume bullets, interview talking points
- `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md`
- `docs/assets/screenshots/` — screenshots captured from the running app

## Security summary

See `SECURITY.md`. Treat evidence content as untrusted. Never upload data you are not authorized to process. Report vulnerabilities privately to the repository owner.

## License

MIT. Original repository ownership and history are preserved.

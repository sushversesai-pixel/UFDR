# Changelog

All notable changes are listed here. This project follows semantic versioning for its own releases.

## 2.0.0 (2026-12-30)

Stable release. PR #1 merged into `main`. The optional public Render demo is deployed and verified on the free plan at https://ufdr-sentinel-demo.onrender.com (public mode, synthetic data only, read-only visitor). The historical `src/firebase.ts` key from commit `33861c6` was reviewed and is a public Firebase web client API key, not a private key or service account; see `SECURITY.md`.

### Security

- Removed shipped default admin password. Local first start generates a random password and writes it to `backend/data/initial_admin_credentials.txt`. Production/public/demo require `UFDR_ADMIN_PASSWORD` and `UFDR_JWT_SECRET`.
- Added `visitor` read-only role and `require_write_access` on all mutating endpoints.
- Fixed cross-case data leak in legacy `POST /query`: it now requires `case_id` and enforces ownership.
- JWT now includes `iss`, `aud`, `jti`, and validates `exp` and `sub`.
- Added password policy (10+ chars, upper, lower, digit), per-email login throttling, request size cap, and tighter CSP (no external fonts).
- Removed unused Firebase files and dependencies; removed hardcoded credential hint from the login page.
- Added optional Fernet encryption at rest for stored evidence, with tests for round trip, hash preservation, temporary plaintext cleanup, wrong key, corrupt ciphertext, and key-file reuse. Encrypted download failure now returns HTTP 409 instead of a server error.

### Forensic integrity

- Evidence list now reports `integrity_status: "not_verified"` until a verify call is made; verify returns stored and current hash with an `intact` flag.
- Timezones are not silently invented: records without source timezone keep `timezone=None`, are treated as UTC for ordering, and are marked `assumed_utc`.
- Coordinates are validated; invalid and missing counts are reported.
- Audit hash payload now includes case ID and target; reports include audit chain summary and evidence hashes.
- Report generation rewritten: fixes case ID handling, separates confirmed anomalies from analyst annotations, and adds traceability fields and limitations.
- Fixed audit-chain break on demo dataset regeneration: the case row and audit events are kept, and only derived data is removed. Audit events are no longer cascade-deleted with a case.

### Analysis quality

- Search: tokenized keyword coverage, phrase bonus, light stemming, filters applied before semantic merge, hybrid score 0.55 semantic + 0.45 keyword, scores and explanations returned, honest `ai_mode`.
- Anomalies: scikit-learn Isolation Forest is optional with a numpy z-score fallback; evidence links, score components, and limits included.
- Timeline: device filter, `timestamp_status` labels, unparsed timestamp count.
- Locations: device/source/date filters, transitions, impossible-travel flags with evidence references and methodology; new interactive offline SVG map workspace.
- Assistant: deterministic question interpretation, prompt-injection pattern removal and flagging, citations with evidence ID and source locator, insufficient-evidence response.
- Added `GET /api/dashboard/stats` (scoped) and `GET /api/system/status` (admin only).
- Added `GET /api/cases/{case_id}/evidence/{evidence_id}/download`.

### Frontend

- Production API base now defaults to the same origin, so the built app works from one FastAPI server and matches the CSP. Vite dev still uses `http://127.0.0.1:8000`.
- Header shows a PUBLIC DEMO badge when demo mode is on and refreshes the case list when the assistant opens.
- Settings skips the admin-only system status call for non-admins, removing console 403 noise.
- API client rewritten with auth-expired handling and real downloads.
- Settings page now shows real account data, working password change, and admin-only system status; placeholder settings are labeled unavailable.
- Sidebar hides admin and write-only items by role.
- Reports use authenticated blob download; Evidence Vault shows inline hash verification results and download.
- Evidence Explorer has pagination; Guided Demo exercises assistant citations.

### Tests, evaluation, docs

- Backend test suite: 94 passed, 1 skipped (optional semantic test; passes when the model is cached and `UFDR_TEST_SEMANTIC=1`). Added `test_encryption.py`, `test_ai_optional.py`, and a demo-regeneration audit-chain test.
- Added Playwright browser tests (`e2e/workflow.spec.ts`, `e2e/visuals.spec.ts`) and a screenshot capture of 11 real screens. Two workflow tests passed, including RBAC and responsive checks; one visual test passed and wrote `docs/assets/screenshots/`.
- Added reproducible benchmark `backend/evaluation/run_benchmark.py` with `--mode lightweight|hybrid`; recorded both runs in `docs/EVALUATION.md`. Hybrid search gave the same top-5 ranking and MRR as lightweight on the small labelled set, with higher memory use (about 206 MB peak vs 11 MB).
- Added Windows PowerShell scripts `setup.ps1`, `start.ps1`, and `stop.ps1`.
- Added `render.yaml` and `.dockerignore`; Dockerfile now honors `$PORT`.
- Fixed `npm audit` findings (25 before, 0 after `npm audit fix`).
- Added architecture, threat model, forensic integrity, parser compatibility, demo guide, deployment, troubleshooting, and portfolio/interview docs.
- CI updated: backend tests, frontend lint and build, browser E2E job, optional AI job, secret scan, Docker build with smoke test.

## 1.0.0 (initial Sentinel rebuild, commit 1e8620a)

- Rebuilt backend with FastAPI, SQLAlchemy, JWT auth, RBAC, case isolation.
- Added ingestion, hashing, audit chain, hybrid search, entities, anomalies, timeline, graph, locations, reports.
- Added synthetic dataset generator, guided demo, and React frontend.

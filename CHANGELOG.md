# Changelog

All notable changes are listed here. This project follows semantic versioning for its own releases.

## 2.0.0 (unreleased hardening on `upgrade/ufdr-sentinel`)

### Security

- Removed shipped default admin password. Local first start generates a random password and writes it to `backend/data/initial_admin_credentials.txt`. Production/public/demo require `UFDR_ADMIN_PASSWORD` and `UFDR_JWT_SECRET`.
- Added `visitor` read-only role and `require_write_access` on all mutating endpoints.
- Fixed cross-case data leak in legacy `POST /query`: it now requires `case_id` and enforces ownership.
- JWT now includes `iss`, `aud`, `jti`, and validates `exp` and `sub`.
- Added password policy (10+ chars, upper, lower, digit), per-email login throttling, request size cap, and tighter CSP (no external fonts).
- Removed unused Firebase files and dependencies; removed hardcoded credential hint from the login page.
- Added optional Fernet encryption at rest for stored evidence.

### Forensic integrity

- Evidence list now reports `integrity_status: "not_verified"` until a verify call is made; verify returns stored and current hash with an `intact` flag.
- Timezones are not silently invented: records without source timezone keep `timezone=None`, are treated as UTC for ordering, and are marked `assumed_utc`.
- Coordinates are validated; invalid and missing counts are reported.
- Audit hash payload now includes case ID and target; reports include audit chain summary and evidence hashes.
- Report generation rewritten: fixes case ID handling, separates confirmed anomalies from analyst annotations, and adds traceability fields and limitations.

### Analysis quality

- Search: tokenized keyword coverage, phrase bonus, light stemming, filters applied before semantic merge, hybrid score 0.55 semantic + 0.45 keyword, scores and explanations returned, honest `ai_mode`.
- Anomalies: scikit-learn Isolation Forest is optional with a numpy z-score fallback; evidence links, score components, and limits included.
- Timeline: device filter, `timestamp_status` labels, unparsed timestamp count.
- Locations: device/source/date filters, transitions, impossible-travel flags with evidence references and methodology; new interactive offline SVG map workspace.
- Assistant: deterministic question interpretation, prompt-injection pattern removal and flagging, citations with evidence ID and source locator, insufficient-evidence response.
- Added `GET /api/dashboard/stats` (scoped) and `GET /api/system/status` (admin only).
- Added `GET /api/cases/{case_id}/evidence/{evidence_id}/download`.

### Frontend

- API client rewritten with auth-expired handling and real downloads.
- Settings page now shows real account data, working password change, and admin-only system status; placeholder settings are labeled unavailable.
- Sidebar hides admin and write-only items by role.
- Reports use authenticated blob download; Evidence Vault shows inline hash verification results and download.
- Evidence Explorer has pagination; Guided Demo exercises assistant citations.

### Tests, evaluation, docs

- New test suite: 81 passed, 1 skipped (optional semantic test).
- Added reproducible benchmark `backend/evaluation/run_benchmark.py` and recorded results in `docs/EVALUATION.md`.
- Added architecture, threat model, forensic integrity, parser compatibility, demo guide, deployment, troubleshooting, and portfolio/interview docs.
- CI updated: backend tests, frontend lint and build, dependency audit reports, secret scan, Docker build.

## 1.0.0 (initial Sentinel rebuild, commit 1e8620a)

- Rebuilt backend with FastAPI, SQLAlchemy, JWT auth, RBAC, case isolation.
- Added ingestion, hashing, audit chain, hybrid search, entities, anomalies, timeline, graph, locations, reports.
- Added synthetic dataset generator, guided demo, and React frontend.

# Portfolio, Resume, and Interview Material

Only use claims you can demonstrate in this repository or in a running demo. Numbers below come from `docs/EVALUATION.md` and the test run recorded on this branch.

## One-line summary

UFDR Sentinel is a local-first digital forensic workspace that ingests structured evidence exports, verifies SHA-256 integrity, and provides traceable search, entity, timeline, graph, anomaly, location, and reporting tools with a read-only public demo mode.

## Two-paragraph portfolio blurb

UFDR Sentinel is a full-stack forensic analysis project built with FastAPI, SQLite, and React + TypeScript. It ingests ZIP, CSV, JSON, XML, and SQLite evidence, stores files with SHA-256 hashes, extracts normalized records and entities, and offers keyword and optional hybrid semantic search with filters. Every result, anomaly, location flag, and assistant answer cites record ID, evidence ID, and source locator so an analyst can check the original evidence.

The project focuses on security and honest limits. It ships no default password, enforces case ownership on every endpoint, blocks read-only visitors from all writes, hardens parsers against ZIP bombs, traversal, and XML attacks, and labels assumed timezones instead of inventing them. Optional AI components (sentence-transformers + FAISS, scikit-learn Isolation Forest, spaCy, Ollama) degrade to zero-cost local fallbacks. It includes a secure test suite and a reproducible synthetic benchmark.

## Resume bullets (measured facts only)

- Built a FastAPI + SQLAlchemy + SQLite forensic backend and React + TypeScript frontend with JWT auth, bcrypt hashing, role-based access (`admin`, `investigator`, `analyst`, read-only `visitor`), and per-case ownership checks.
- Hardened evidence ingestion for ZIP, CSV, JSON, XML, and SQLite: streamed upload caps, path traversal and symlink rejection, archive entry/size/ratio/depth limits, defusedxml XML parsing, and read-only immutable SQLite opens.
- Implemented SHA-256 integrity verification, an optional Fernet encryption-at-rest mode, a hash-linked audit chain with verification, and traceable PDF/DOCX/JSON/CSV reports listing evidence hashes and record references.
- Built deterministic evidence-grounded retrieval with citations, prompt-injection text removal and flagging, and an insufficient-evidence response; added optional hybrid retrieval (0.55 semantic + 0.45 keyword) and documented its fallback behavior.
- Implemented offline location intelligence (SVG map, no external map requests) with haversine transitions and impossible-travel flags linked to evidence references and methodology.
- Wrote a 95-test pytest suite (94 passed, 1 skipped optional semantic test; passes with the cached model) covering auth/RBAC, cross-case isolation, parser safety, ingestion, analysis, encryption at rest, Isolation Forest and fallback, reports, audit chain, and demo end-to-end flow.
- Added Playwright browser tests against a real backend: a 25-step investigation workflow with RBAC and responsive checks, plus capture of 11 real screenshots.
- Added a reproducible synthetic evaluation script and recorded measured results: email entity F1 1.0 on a small controlled synthetic dataset, top-5 recall 1.0 and MRR 1.0 for three labelled synthetic queries, correct impossible-travel flag on the inserted pair, and 11.14 MB peak traced Python memory in lightweight mode (about 206 MB in hybrid mode with the embedding model). Hybrid search gave the same ranking as lightweight on the small set (see `docs/EVALUATION.md` for environment and caveats).

Adjust numbers if you re-run on another machine.

## Interview talking points

### 1. What was the most important bug you found?

The legacy `POST /query` endpoint did not require a case ID per caller; it could search across another user's records. I made `case_id` mandatory and ran it through the same ownership check as the primary API. I also added tests that a second user gets 403 on another user's case for both the new and legacy endpoints.

### 2. How do you prevent false claims in a forensic tool?

- The evidence list says `not_verified` until a verify call recomputes the hash.
- Timestamps without timezone are marked `assumed_utc`, not silently converted as truth.
- Location flags and anomalies list methodology, threshold, and causes of false positives.
- The assistant only cites retrieved records and says "insufficient evidence" when nothing matches.
- Reports separate confirmed anomalies from analyst notes and include limitations.
- The benchmark states definitions and that synthetic numbers do not generalize.

### 3. Why make AI optional?

Cost, reproducibility, and portability. On a Windows laptop, heavy packages may need large downloads or can be blocked by security policy. Lightweight mode runs keyword-only search with no downloads. The anomaly service treats scikit-learn as optional and falls back to numpy z-scores. The app stays usable and tests stay deterministic.

### 4. How did you secure file ingestion?

Defense in depth: size cap before buffering, filename sanitization, format check, ZIP entry name checks (no absolute paths, drive letters, `..`, null bytes), symlink mode rejection, `Path.resolve().relative_to()` containment, extracted-size and compression-ratio checks, depth limit, entry count limit, `defusedxml` for XML, and read-only immutable SQLite connections with quoted identifiers. Each has a test.

### 5. How does the public demo stay safe?

A `visitor` role is read-only and blocked by `require_write_access` on every mutation. Demo generation is admin-only and large datasets are disabled in demo mode. Default registration is off. Demo cases are synthetic (`PUBLIC-DEMO`). The rate limit for assistant calls is stricter in demo mode. Limitations are documented: in-memory limits per process, no external audit anchoring.

### 6. What is the audit chain and what are its limits?

Each event hashes the previous hash plus its payload, case, actor, and target. Verification recomputes the chain. It is tamper-evident for casual edits, but someone with database access can rebuild the whole chain. Real chain of custody needs external anchoring, signing keys held separately, or write-once storage.

### 7. What would you do next?

Add parser aliases and fixtures for real UFDR field layouts; replace the in-memory rate limiter with a shared store if deploying multi-worker; add external audit anchoring; add report hash verification in the UI; add key rotation and database encryption; add a shared rate-limit store and persistent disk if the demo moves off the free plan; and watch the GitHub Actions runs for backend, frontend, E2E, secret scan, and Docker smoke test.

## Five-minute live demo outline

See `docs/DEMO_GUIDE.md`.

## What not to claim

- Do not claim a public deployment unless you have a live URL you tested.
- Do not claim semantic search accuracy; the hybrid run matched lightweight on three small synthetic queries and did not improve them.
- Do not claim local Docker runtime; only the CI Docker job verifies it.
- Do not claim the demo is production-ready; it is a free Render service with synthetic data, sleeps when idle, and resets on restart.
- Do not call anomaly or location flags proof of wrongdoing.
- Do not call the audit chain legally admissible chain of custody.
- Do not claim native Cellebrite UFDR binary support.

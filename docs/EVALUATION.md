# Evaluation

This document records measured results for UFDR Sentinel. All data is synthetic and fictional. Metrics describe a small controlled dataset and are not claims about real UFDR evidence or about semantic search quality.

## How to reproduce

```bash
cd backend
python evaluation/run_benchmark.py --mode lightweight --out evaluation/results_lightweight.json
python evaluation/run_benchmark.py --mode hybrid --out evaluation/results_hybrid.json
```

The script:
- sets isolated temporary data/upload/vector directories before importing the app,
- `--mode lightweight` forces `UFDR_LIGHTWEIGHT_MODE=true`; `--mode hybrid` turns it off and loads the cached sentence-transformers model,
- uses local mode, a deterministic admin, high rate limits, and no Ollama,
- runs through the public HTTP API with FastAPI `TestClient`,
- prints JSON and optionally writes it to a file.

Committed result files: `backend/evaluation/results_lightweight.json` and `backend/evaluation/results_hybrid.json`. The script source is `backend/evaluation/run_benchmark.py`.

## Environment (as measured)

- OS: Windows 10 (build 26300), CPU-only
- Python: 3.11.9
- Node: 24.13.0 (frontend build)
- Retrieval mode: `keyword-only` (`UFDR_LIGHTWEIGHT_MODE=true`) and `hybrid` (lightweight mode off, `sentence-transformers/all-MiniLM-L6-v2` loaded from the local cache with `HF_HUB_OFFLINE=1`)
- Optional AI: Ollama disabled; scikit-learn Isolation Forest available in this run (CPU); spaCy model not installed
- Database: temporary SQLite
- Date of run: 2026-12-29 (UTC)

Note: on an earlier run the Windows Application Control policy blocked a scikit-learn DLL. In this run sklearn imported correctly and the Isolation Forest path ran. The numpy fallback still exists and is tested with `HAS_SKLEARN=False`.

## Controlled dataset

Eight synthetic records are uploaded as one JSON evidence file:

1. message: "Wire transfer of $9,500 to account 99887766 is urgent" (02:15 UTC)
2. message: "Contact alice@example.com or call +1 (555) 010-1234 about the meeting."
3. message: "Please confirm the wire transfer receipt"
4. call: "Call to +1 555 010 2222 about the delivery"
5. location: New York (40.7128, -74.0060), 13:00 UTC
6. location: Los Angeles (34.0522, -118.2437), 13:30 UTC
7. message from `unknown@newcontact.example` (one-time contact)
8. message: "Invoice 123 attached"

Labelled search queries: "wire transfer" → records {1, 3}; "delivery call" → {4}; "invoice attached" → {8}.

## Results

### Search (top 5)

| Query | Relevant | Lightweight top 5 | Hybrid top 5 | P@5 | R@5 | Reciprocal rank |
| --- | --- | --- | --- | --- | --- | --- |
| wire transfer | 1, 3 | 3, 1 | 3, 1 | 0.40 | 1.00 | 1.00 |
| delivery call | 4 | 4, 2 | 4, 2 | 0.20 | 1.00 | 1.00 |
| invoice attached | 8 | 8 | 8 | 0.20 | 1.00 | 1.00 |
| **Mean** | | | | **0.267** | **1.000** | **1.000 (MRR)** |

Both modes gave the same ranking on this set. Hybrid did not improve the result and did not make it worse. Definitions: P@5 = relevant hits / 5; R@5 = relevant hits / number of relevant records; reciprocal rank uses the first relevant result. Small labelled set: interpret as a smoke check, not a benchmark of search quality.

### Entity extraction

- Entity types found: email, financial, person, phone
- Emails: 4 expected, 4 extracted, precision 1.000, recall 1.000, F1 1.000
- Known phone `+1 (555) 010-1234` normalized to `15550101234`: found = true
- Definition: email precision/recall against the four addresses placed in the controlled dataset. This is a regex check on clean synthetic text; real exports are noisier.

### Location intelligence

- Mapped events: 2; transitions: 1; impossible-travel flags: 1
- Inserted New York → Los Angeles pair (30 minutes) flagged: true
- Method: haversine distance, 900 km/h plausibility threshold; see `FORENSIC_INTEGRITY.md`.

### Anomaly detection

- Controlled dataset: 1 anomaly, type `newly_observed_contact`.
- Isolation Forest path on the synthetic demo case (small, seed 42): a `statistical_outlier` anomaly is created with `method: "Isolation Forest"`, a bounded score (0–1), an explanation with outlier ratio and band, and limitations text. A second run gives the same score and count because `random_state` is fixed.
- Tests in `backend/tests/test_ai_optional.py` cover the model path, the fallback path when sklearn is unavailable, small datasets (below the 20-record threshold), records with missing timestamps, and direct determinism of the model.
- No precision/recall is reported: the dataset is too small for a meaningful anomaly benchmark.

### Assistant citations

- Question: "wire transfer urgent"
- Mode: deterministic (both runs); citations: 2
- Citation validity: 1.000 (cited record exists, has source locator)
- Citation term grounding: 1.000 (snippet contains a query term)
- Insufficient evidence: false
- Definition: validity and grounding are structural checks. This is not a factuality score.

### Ingestion

- Controlled JSON file: 8 records in about 2 s in lightweight mode.
- Synthetic demo case (small, seed 42): 76 records in 13.57 s (5.6 records/s) in lightweight mode and 9.88 s (7.7 records/s) in the hybrid run.
- Note: these times include deterministic data generation, JSON serialisation, ingestion, entity extraction, and index rebuild. They were measured through the test client on this laptop and are not optimized throughput numbers.

### Latency (10 runs each, test client, single process)

| Operation | Case | Lightweight p50 / p95 (ms) | Hybrid p50 / p95 (ms) |
| --- | --- | --- | --- |
| Search | controlled (8 records) | 72.7 / 90.9 | 66.7 / 80.7 |
| Timeline | controlled | 77.3 / 82.2 | 34.8 / 59.2 |
| Locations | controlled | 74.7 / 85.2 | 41.4 / 61.6 |
| Graph | controlled | 150.4 / not recorded | 63.7 / 104.1 |
| Search | demo (76 records) | 88.3 / 98.3 | 78.4 / 85.5 |

The lightweight run did not store the graph p95 value. The hybrid run is the recorded value for both columns.

### Report generation (demo case, 76 records)

| Format | Lightweight time (ms) / size (bytes) | Hybrid time (ms) / size (bytes) |
| --- | --- | --- |
| PDF | 2173 / 14292 | 759 / 14282 |
| DOCX | 1520 / 39274 | 730 / 39268 |
| JSON | 392 / 51111 | 165 / 51111 |
| CSV | 356 / 21386 | 152 / 21386 |

### Audit chain and memory

- Audit chain valid: true in both runs.
- Peak traced Python memory: 11.14 MB (lightweight) and 205.88 MB (hybrid, includes the embedding model and FAISS).
- tracemalloc measures Python allocations only; native library memory is excluded. The hybrid memory value is much higher because the sentence-transformer model is loaded in the same process.

## Tests

```bash
cd backend
python -m pytest tests/ -q
```

Observed result on this machine: **94 passed, 1 skipped** in about 77 s. The skipped test is the optional semantic-search test, which runs only when `UFDR_TEST_SEMANTIC=1`. With the model cached and `HF_HUB_OFFLINE=1`, that test passes.

Test modules:
- `test_auth_rbac.py` — auth config, no default credentials, password policy, login throttling, JWT validation, RBAC, visitor read-only, admin user management, last-admin protection, 401/403.
- `test_ingestion.py` — upload validation, unsupported format 415, size limits, ZIP traversal/symlink/bomb/entry/depth limits, XML entity rejection, SQLite read-only, hashing, duplicate detection, download, timestamps and timezone handling, coordinate validation.
- `test_analysis.py` — search relevance and filters, case isolation, entity normalization, anomaly detection and review, timeline status, locations and impossible travel, graph, assistant citations and injection handling; optional semantic test.
- `test_encryption.py` (new) — encrypted round trip, hash preserved, download bytes, temporary plaintext cleanup, logs free of plaintext, unauthorized 403, duplicate detection, wrong key, corrupt ciphertext, key-file generation and reuse, invalid key, plaintext mode.
- `test_ai_optional.py` (new) — Isolation Forest path and reproducibility, fallback when sklearn is unavailable, small dataset, missing timestamps, direct model determinism.
- `test_reports_audit.py` — report formats and traceability, annotations separation, audit hash chain and tamper detection, audit scoping, demo regeneration keeps the chain valid.
- `test_demo_e2e.py` — demo visitor read-only flow, demo generation restrictions, legacy endpoint parity and cross-case protection.

### Browser tests

- `e2e/workflow.spec.ts`: 2 passed (about 1.6 min) with installed Chrome. One test runs a 25-step investigation workflow on a real backend: admin login, create investigator, create case, add note, upload CSV, verify SHA-256 in the vault, explore records, query and assistant citations, entities, timeline, graph, anomaly detection and confirmation, locations map with a flag, four report downloads (PDF/DOCX/JSON/CSV) with SHA-256 notices, audit chain valid, non-admin settings message, logout, visitor read-only UI, and API 403 checks for cross-case access, writes, user management, and upload. A second test checks 1920×1080, 1440×900, and 1024×768 for no horizontal overflow.
- `e2e/visuals.spec.ts`: 1 passed; captures the 11 screenshots in `docs/assets/screenshots/`.

## Frontend checks

- `npm run build` (`tsc -b && vite build`): passed; main bundle about 518 kB, CSS about 24 kB.
- `npm run lint`: 0 errors; 48 warnings (existing `any` types and data-loading effects, downgraded to warnings in `eslint.config.js` with comments).
- `npm audit`: 25 findings before `npm audit fix` (1 low, 10 moderate, 12 high, 2 critical, all in the dev/build toolchain); 0 findings after `npm audit fix`.

## Not evaluated

- Search quality on real UFDR exports (no real evidence is included in the repository).
- Anomaly precision/recall on a labelled dataset.
- Multi-worker or concurrent load, memory at large dataset sizes.
- Local Docker runtime (the Docker daemon was not running on this machine). The GitHub Actions Docker job builds the image and runs a smoke test.
- Ollama with a live model.
- A finished public deployment.

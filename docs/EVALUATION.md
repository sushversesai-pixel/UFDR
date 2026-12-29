# Evaluation

This document records measured results for UFDR Sentinel. All data is synthetic and fictional. Metrics describe a small controlled dataset and are not claims about real UFDR evidence or about semantic search.

## How to reproduce

```bash
cd backend
python evaluation/run_benchmark.py --out evaluation/results_lightweight.json
```

The script:
- sets isolated temporary data/upload/vector directories before importing the app,
- forces `UFDR_LIGHTWEIGHT_MODE=true`, local mode, deterministic admin, high rate limits, and no Ollama,
- runs through the public HTTP API with FastAPI `TestClient`,
- prints JSON and optionally writes it to a file.

Committed result file: `backend/evaluation/results_lightweight.json`. The script source is `backend/evaluation/run_benchmark.py`.

## Environment (as measured)

- OS: Windows 10 (build 26300), CPU-only
- Python: 3.11.9
- Node: 24.13.0 (frontend build)
- Retrieval mode: `keyword-only` (`UFDR_LIGHTWEIGHT_MODE=true`)
- Optional AI: Ollama disabled; semantic search off; scikit-learn Isolation Forest unavailable on this machine (Windows Application Control blocks the `_partitioner` DLL), so the numpy fallback is active
- Database: temporary SQLite
- Date of run: 2026-12-29 (UTC)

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

### Search (keyword-only, top 5)

| Query | Relevant | Returned top 5 | P@5 | R@5 | Reciprocal rank |
| --- | --- | --- | --- | --- | --- |
| wire transfer | 1, 3 | 3, 1 | 0.40 | 1.00 | 1.00 |
| delivery call | 4 | 4, 2 | 0.20 | 1.00 | 1.00 |
| invoice attached | 8 | 8 | 0.20 | 1.00 | 1.00 |
| **Mean** | | | **0.267** | **1.000** | **1.000 (MRR)** |

Definitions: P@5 = relevant hits / 5; R@5 = relevant hits / number of relevant records; reciprocal rank uses the first relevant result. Small labelled set: interpret as a smoke check, not a benchmark of search quality.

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

- Created: 1 anomaly, type `newly_observed_contact`
- No precision/recall is reported: the dataset is too small for a meaningful anomaly benchmark. The demo case of 76 records is also available via the API and Guided Demo.

### Assistant citations

- Question: "wire transfer urgent"
- Mode: deterministic; citations: 2
- Citation validity: 1.000 (cited record exists, has source locator)
- Citation term grounding: 1.000 (snippet contains a query term)
- Insufficient evidence: false
- Definition: validity and grounding are structural checks. This is not a factuality score.

### Ingestion

- Controlled JSON file: 8 records in 2.06 s → 3.9 records/s
- Synthetic demo case (small, seed 42): 76 records in 13.57 s → 5.6 records/s
- Note: these times include deterministic data generation (for the demo case), JSON serialisation, ingestion, entity extraction, and index rebuild. They were measured through the test client on this laptop and are not optimized throughput numbers.

### Latency (10 runs each, test client, single process)

| Operation | Case | p50 (ms) | p95 (ms) |
| --- | --- | --- | --- |
| Search | controlled (8 records) | 72.7 | 90.9 |
| Timeline | controlled | 77.3 | 82.2 |
| Locations | controlled | 74.7 | 85.2 |
| Graph | controlled | 150.4 | 187.3 |
| Search | demo (76 records) | 88.3 | 98.3 |

### Report generation (demo case, 76 records)

| Format | Time (ms) | Size (bytes) |
| --- | --- | --- |
| PDF | 2173 | 14292 |
| DOCX | 1520 | 39274 |
| JSON | 392 | 51111 |
| CSV | 356 | 21386 |

### Audit chain and memory

- Audit chain valid: true; events: 11
- Peak traced Python memory (tracemalloc): 11.14 MB; current at end: 8.81 MB
- tracemalloc measures Python allocations only; native library memory is excluded.

## Tests

```bash
cd backend
python -m pytest tests/ -q
```

Observed result on this machine: **81 passed, 1 skipped** in about 96 s. The skipped test is the optional semantic-search test, which runs only when `UFDR_TEST_SEMANTIC=1`.

Test modules:
- `test_auth_rbac.py` — auth config, no default credentials, password policy, login throttling, JWT validation, RBAC, visitor read-only, admin user management, last-admin protection, 401/403.
- `test_ingestion.py` — upload validation, unsupported format 415, size limits, ZIP traversal/symlink/bomb/entry/depth limits, XML entity rejection, SQLite read-only, hashing, duplicate detection, download, timestamps and timezone handling, coordinate validation.
- `test_analysis.py` — search relevance and filters, case isolation, entity normalization, anomaly detection and review, timeline status, locations and impossible travel, graph, assistant citations and injection handling.
- `test_reports_audit.py` — report formats and traceability, annotations separation, audit hash chain and tamper detection, audit scoping.
- `test_demo_e2e.py` — demo visitor read-only flow, demo generation restrictions, legacy endpoint parity and cross-case protection.

## Frontend checks

- `npm run build` (`tsc -b && vite build`): passed; main bundle about 517 kB (158 kB gzip), CSS about 24 kB.
- `npm run lint`: 0 errors; 48 warnings (existing `any` types and data-loading effects, downgraded to warnings in `eslint.config.js` with comments).
- No browser end-to-end test suite is included. UI flows were not automatically browser-tested.

## Not evaluated

- Semantic/hybrid retrieval quality (model unavailable in the verified run).
- Windows Application Control caused scikit-learn to fail; the fallback path was exercised, the Isolation Forest path was not run in this result.
- Real UFDR exports (no real evidence is included in the repository).
- Multi-worker / concurrent load, memory at large dataset sizes, Docker runtime.

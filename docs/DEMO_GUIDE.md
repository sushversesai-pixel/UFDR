# Five-Minute Demo Guide

Goal: show a complete, traceable workflow on synthetic data with zero cost.

## Before you start

1. Run setup once: `powershell -ExecutionPolicy Bypass -File setup.ps1` (creates the venv, installs core dependencies, builds the frontend).
2. Start the single service: `powershell -ExecutionPolicy Bypass -File start.ps1` (lightweight mode on 127.0.0.1:8000).
3. If this is the first start, read `backend/data/initial_admin_credentials.txt` for the one-time admin password. Otherwise use the password you set in `UFDR_ADMIN_PASSWORD`.
4. Open http://127.0.0.1:8000 and sign in.

Manual start without the script:
```bat
cd backend
set UFDR_LIGHTWEIGHT_MODE=true
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Script

1. **Sign in** with the admin account. Point out: no default password is shipped; the credentials file is created once and should be deleted after login.
2. **Guided Demo**: open Guided Demo and click **Start Guided Demo**. It runs on a fresh synthetic case and shows real backend steps:
   - synthetic dataset generation,
   - evidence SHA-256 verification,
   - keyword search,
   - assistant question with citations,
   - timeline,
   - relationship graph,
   - anomaly detection,
   - custody trail,
   - PDF report generation.
3. **Dashboard**: open Dashboard. Show counts coming from `/api/dashboard/stats` (cases, evidence, records, pending anomalies).
4. **Evidence Vault**: open the demo case, click **Verify SHA-256** on `synthetic_evidence.json`. Show stored hash, current hash, and the intact badge. Mention that the list says `not verified` until this check runs.
5. **Query Analyzer / Analysis Results**: run a query such as "show messages about financial transfers". Show:
   - retrieval mode (`keyword-only` in lightweight mode),
   - match score and explanation,
   - assistant answer with citations (record ID, evidence ID, source locator),
   - uncertainty and "leads, not conclusions" notice.
6. **Location Intelligence**: open for the demo case. Show the offline SVG map, click points, and point out:
   - impossible-travel flag between New York and Los Angeles in 30 minutes,
   - flagged transitions in red,
   - evidence IDs and source locators on the flag,
   - methodology and limits,
   - "no external map requests".
7. **Anomaly Analysis**: run detection if the case has none yet. Show an anomaly with method, score, observed vs baseline, linked evidence/records, and limitations. Confirm or dismiss one to show analyst review is recorded.
8. **Timeline**: show `verified_timezone` vs `assumed_utc` labels and the note about unparsed timestamps.
9. **Reports**: generate an investigation report in PDF. Show that the file downloads and the notice includes the SHA-256. Open the report and point out evidence hashes, record references, confirmed anomalies separated from annotations, and audit chain status.
10. **Audit Trail**: open the demo case trail and show the chain valid badge. Mention the limit: local hash-linked chain is tamper-evident, not tamper-proof.
11. **Settings** (optional): sign in as admin, open System Status to show AI mode, counts, limits, and security notes. Mention that 2FA, API keys, and notifications are listed as unavailable because they are not implemented.

## If you show the public demo mode

- Use the prepared `render.yaml` blueprint or set `UFDR_DEMO_MODE=true`, `UFDR_VISITOR_PASSWORD`, and `UFDR_ENV=public` plus secrets per `DEPLOYMENT.md`.
- Sign in as the visitor. Show the PUBLIC DEMO badge, that write pages are hidden, and that direct write API calls return 403. Only synthetic cases are present.
- Say clearly that all demo data is fictional.
- On the free Render plan the disk is ephemeral: data resets on restart, and the first request after idle is slow.
- Live public demo (verified 2026-12-30): https://ufdr-sentinel-demo.onrender.com . Ask the owner for the visitor password; it is not in the repository. Open the URL before you show it, and wait for the cold start after idle.

## Honest statements to use

- "The assistant retrieves and cites records. It does not decide guilt."
- "Impossible travel and anomalies are leads. Timezone errors or GPS error can cause false positives."
- "Semantic search is optional. In lightweight mode the app uses keyword-only retrieval."
- "Anomaly scores are leads for review. Isolation Forest is optional and falls back to a z-score method."
- "The public demo at https://ufdr-sentinel-demo.onrender.com uses synthetic data only and is read-only for visitors."

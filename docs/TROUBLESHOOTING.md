# Troubleshooting

## I cannot log in and no password is shown

No default password is shipped. On a fresh local start, the backend writes one-time admin credentials to `backend/data/initial_admin_credentials.txt`. Open that file, sign in, change the password in Settings, then delete the file. If you set `UFDR_ADMIN_PASSWORD` before first start, use that password. If an old database still has an older admin password hash, either sign in with the old password or remove the local database (`backend/data/ufdr_sentinel.db`) and restart to bootstrap again.

## Sign-up is not visible on the login page

Self-registration is off by default (`UFDR_ALLOW_SELF_REGISTRATION=false`). An admin can create users in User Management, or set the variable to `true` and restart.

## Backend starts, then fails with "UFDR_JWT_SECRET must be set"

`UFDR_ENV` is `production`, `public`, or `demo`. Set a random `UFDR_JWT_SECRET` of at least 32 characters and `UFDR_ADMIN_PASSWORD` with the required policy. Locally use `UFDR_ENV=local`.

## "Startup failed: UFDR_VISITOR_PASSWORD must be set"

Demo mode is on in a public mode. Set `UFDR_VISITOR_PASSWORD` (10+ chars, upper, lower, digit), or disable `UFDR_DEMO_MODE` locally.

## Frontend loads but every request fails with CORS or CSP errors

- For dev mode, make sure `UFDR_CORS_ORIGINS` includes the page origin (`http://localhost:5173` and/or `http://127.0.0.1:5173`).
- `VITE_API_BASE` changes the API base URL at build time. The default is `http://127.0.0.1:8000`.
- For single-service mode, build the frontend (`npm run build`) and open the FastAPI port (8000), not the Vite port. The CSP allows connections only to the same origin.

## `scikit-learn` fails to import: "Application Control policy has blocked this file"

This machine blocks the sklearn `_partitioner` DLL. The anomaly service treats sklearn as optional and uses a numpy z-score fallback. Semantic search needs FAISS and sentence-transformers, not sklearn. To avoid downloads and heavy imports entirely, set `UFDR_LIGHTWEIGHT_MODE=true`. The test suite uses lightweight mode; the semantic test is skipped unless `UFDR_TEST_SEMANTIC=1`.

## pip install fails for a heavy package

Install the minimal runtime instead:

```bash
pip install -r backend/requirements-core.txt
```

Then run with `UFDR_LIGHTWEIGHT_MODE=true`. spaCy model `en_core_web_sm` is not installed by pip; without it, entity extraction uses the regex and capitalization heuristics.

## Upload returns 415 Unsupported evidence format

Accepted formats are ZIP, CSV, JSON, XML, SQLite (`.db`, `.sqlite`, `.sqlite3`, or a SQLite header). Native UFDR binary files are not parsed. Export structured data or place supported files in a ZIP. See `PARSER_COMPATIBILITY.md`.

## Upload returns 413

The file or request body is over `UFDR_MAX_UPLOAD_BYTES` (default 100 MiB). Increase the variable if appropriate, and keep the request body cap in mind.

## ZIP upload fails with "Unsafe archive path" or "compression ratio exceeds safety limit"

The archive contains absolute paths, drive letters, `..`, symlinks, too many entries, too much extracted data, too deep nesting, or a suspicious compression ratio. Repack it cleanly. Limits are configurable with `UFDR_MAX_*` variables.

## The map is blank or has no points

The case has no valid latitude/longitude with a parseable timestamp. Check the counts shown above the map (invalid coordinates, missing coordinates, missing timestamps). Coordinates must be numeric `latitude`/`longitude` in `[-90, 90]` and `[-180, 180]`.

## A location flag looks wrong

Check the original timestamps and whether records show `timezone_assumed`. A missing source timezone can make two records look minutes apart. GPS error, clock drift, and multiple devices also cause false positives. Flags are leads, not proof.

## Demo button does nothing or returns 403

In demo mode, dataset generation is admin-only and large generation is disabled. For a non-admin account, use an existing synthetic case from the case list. Also check the browser console for network errors; the assistant in the header requires a selected case.

## Reports fail or download does not start

Ensure you are signed in with a non-visitor account (visitor is read-only). For direct downloads, the API sets `Content-Disposition` and the frontend uses an authenticated fetch. If a browser extension blocks blob downloads, try another browser.

## Tests fail on my machine

Run from the `backend` directory:

```bash
python -m pytest tests/ -q
```

Tests use isolated temporary directories and set `UFDR_LIGHTWEIGHT_MODE=true`. If pytest is missing, install dependencies with `pip install -r requirements.txt` (includes pytest) or install pytest separately. Tests take about 1 to 2 minutes on a laptop CPU.

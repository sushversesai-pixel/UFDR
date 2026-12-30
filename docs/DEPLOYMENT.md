# Deployment

## Status

- **Local run**: verified on Windows with Python 3.11 and Node 24, including the PowerShell scripts `setup.ps1`, `start.ps1`, and `stop.ps1` (syntax checked, not yet run end to end on a fresh machine).
- **Docker image**: a multi-stage Dockerfile builds the frontend and runs one non-root uvicorn process. The local Docker daemon was not running on this machine, so local build and runtime are not verified. The GitHub Actions `docker` job builds the image and runs a smoke test (health, index title, login, stats, non-root UID).
- **Public hosting**: deployed on Render free plan and verified on 2026-12-30 at https://ufdr-sentinel-demo.onrender.com. Public mode, demo mode, synthetic case `PUBLIC-DEMO`, visitor read-only access, visitor write blocks, registration block, and unauthenticated blocks passed live checks. Free plan limits apply: sleeps when idle, ephemeral disk, single worker, in-memory rate limits.

## Option A: Local Windows (zero cost)

```bat
cd backend
python -m pip install -r requirements-core.txt
set UFDR_LIGHTWEIGHT_MODE=true
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Serve the built frontend from the same process:

```bat
npm ci
npm run build
```

`UFDR_FRONTEND_DIR` defaults to `../dist` from `backend/`. Open http://127.0.0.1:8000. The browser sends requests to the same origin, which matches the CSP (`connect-src 'self'`).

For development with hot reload, run `npm run dev` on http://127.0.0.1:5173 and keep `UFDR_CORS_ORIGINS` at its default (`http://localhost:5173,http://127.0.0.1:5173`).

## Option B: Docker (single service)

```bash
cp backend/.env.example .env   # edit .env: set UFDR_JWT_SECRET and UFDR_ADMIN_PASSWORD
docker compose up --build
```

Open http://127.0.0.1:8000. The compose file binds only to `127.0.0.1`. It refuses to start without `UFDR_JWT_SECRET` and `UFDR_ADMIN_PASSWORD`. The image uses `requirements-core.txt`, lightweight mode, a non-root user, and a healthcheck on `/health`.

Without compose:

```bash
docker build -t ufdr-sentinel:local .
docker run --rm -p 127.0.0.1:8000:8000 \
  -e UFDR_ENV=local \
  -e UFDR_JWT_SECRET="replace-with-32-plus-random-characters" \
  -e UFDR_ADMIN_PASSWORD="$UFDR_ADMIN_PASSWORD" \
  -v ufdr_data:/app/backend/data \
  -v ufdr_uploads:/app/backend/uploads \
  ufdr-sentinel:local
```

Notes:
- Data persists in named volumes. Back up both data and uploads together.
- The container runs with `UFDR_ENV=local` by default so it can start on a laptop. For any shared host set `UFDR_ENV=public` (or `production`), which requires secrets and blocks localhost CORS in production.
- Local Docker build and runtime could not be verified on this machine because the Docker daemon was not running. The CI Docker job is the verification path; check its result in the PR.

## Windows PowerShell scripts

From the repository root in PowerShell:

```powershell
.\setup.ps1     # create .venv, install requirements-core.txt, build the frontend
.\start.ps1     # start one service on 127.0.0.1:8000 (checks the port first)
.\stop.ps1      # stop the uvicorn process on port 8000 only if it matches app.main
```

The scripts bind to localhost only, do not kill unrelated processes, and print clear next steps when a port is busy.

## Option C: Public demo on Render (free blueprint)

`render.yaml` defines one free Docker web service for a synthetic-data demo. Because the free plan has an ephemeral disk, the app is stateless: on start it recreates the synthetic demo case from the seed and creates the read-only visitor account. All data is lost on restart or redeploy.

Steps for the owner:

1. Create a Render account and connect the GitHub repository `sushversesai-pixel/UFDR`.
2. Choose **New > Blueprint** and select `render.yaml` on the release branch.
3. Set these secret values in the Render dashboard (do not commit them): `UFDR_ADMIN_PASSWORD`, `UFDR_VISITOR_PASSWORD`, `UFDR_JWT_SECRET` (32+ random characters). Set `UFDR_CORS_ORIGINS` to the real `https://<service>.onrender.com` URL that Render assigns.
4. Wait for the deploy, open the URL, sign in as the visitor, and confirm the PUBLIC DEMO badge and a synthetic case.

`render.yaml` sets: `UFDR_ENV=public`, `UFDR_DEMO_MODE=true`, `UFDR_LIGHTWEIGHT_MODE=true`, `UFDR_ALLOW_SELF_REGISTRATION=false`, `UFDR_FRONTEND_DIR=/app/dist`, and the fixed admin/visitor emails. The Dockerfile listens on `$PORT`.

Limits of the free service: 512 MB RAM, CPU shared, sleeps after idle time (first request is slow), ephemeral disk, single worker. Use only synthetic data. Never upload real evidence. Sign in as admin only for maintenance; do not put real passwords or evidence in the demo.

Deployed URL (verified 2026-12-30): https://ufdr-sentinel-demo.onrender.com . If the service is changed or redeployed, open it again and repeat the checks before you claim it works. Do not claim a deployed URL that you have not opened.

For a host with a persistent volume, set the same variables and add a volume for `/app/backend/data` and `/app/backend/uploads`.

## Environment checklist for production

| Variable | Required value |
| --- | --- |
| `UFDR_ENV` | `production` or `public` |
| `UFDR_JWT_SECRET` | Random, 32+ characters |
| `UFDR_ADMIN_PASSWORD` | Strong password, policy compliant |
| `UFDR_ADMIN_EMAIL` | Real admin email |
| `UFDR_VISITOR_PASSWORD` | Required when `UFDR_DEMO_MODE=true` in public mode |
| `UFDR_CORS_ORIGINS` | Exact HTTPS origin(s); no localhost in production |
| `UFDR_LIGHTWEIGHT_MODE` | `true` for low-resource hosts |
| `UFDR_ALLOW_SELF_REGISTRATION` | `false` unless intended |
| `UFDR_MAX_UPLOAD_BYTES` | Set to a value your proxy also enforces |

Startup calls `validate_runtime()` and fails closed when required secrets are missing or weak.

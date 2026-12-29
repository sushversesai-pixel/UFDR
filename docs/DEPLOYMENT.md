# Deployment

## Status

- **Local run**: verified on Windows with Python 3.11 and Node 24.
- **Docker image**: build instructions are in the repository. See the CI/Docker notes below for the latest observed status.
- **Public hosting**: not deployed by this repository. No free host with persistent SQLite storage and an always-on backend was selected or verified.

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
  -e UFDR_ADMIN_PASSWORD="YourStrongPass1" \
  -v ufdr_data:/app/backend/data \
  -v ufdr_uploads:/app/backend/uploads \
  ufdr-sentinel:local
```

Notes:
- Data persists in named volumes. Back up both data and uploads together.
- The container runs with `UFDR_ENV=local` by default so it can start on a laptop. For any shared host set `UFDR_ENV=public` (or `production`), which requires secrets and blocks localhost CORS in production.
- Tests for the container build are not claimed unless recorded in the PR.

## Option C: Public demo (honest assessment)

A free always-on public demo needs: HTTPS, persistent disk for SQLite and uploads, environment secrets, and resource limits. Free tiers that sleep, use ephemeral disks, or forbid persistent disks do not fit.

If you deploy publicly:

1. Use a host that provides a persistent volume.
2. Set:
   - `UFDR_ENV=public`
   - `UFDR_JWT_SECRET` (32+ random chars)
   - `UFDR_ADMIN_PASSWORD` (strong; keep the admin account private)
   - `UFDR_DEMO_MODE=true`
   - `UFDR_VISITOR_PASSWORD` (shared read-only login)
   - `UFDR_LIGHTWEIGHT_MODE=true`
   - `UFDR_ALLOW_SELF_REGISTRATION=false`
   - `UFDR_CORS_ORIGINS=https://your-domain`
3. Put HTTPS termination and request-size limits at a reverse proxy in front of one uvicorn worker. Do not expose uvicorn directly.
4. Use only synthetic data. Never upload real evidence to a public instance.
5. Accept the limits: in-memory rate limits are per process, single worker only; no external audit anchoring; no backups unless you configure them.

Do not claim a deployed URL until it exists and you have opened it.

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

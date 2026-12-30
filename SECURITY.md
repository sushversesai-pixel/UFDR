# Security Policy

## Reporting a vulnerability

Report vulnerabilities privately to the repository owner (GitHub: `sushversesai-pixel`). Do not open a public issue for an unpatched vulnerability. Include steps to reproduce, impact, and the affected endpoint or file.

## Supported version

| Version | Supported |
| --- | --- |
| 2.x (`upgrade/ufdr-sentinel`) | Yes |

## Security model

- **Authentication**: JWT bearer tokens signed with HS256, with issuer, audience, `jti`, `exp`, and `sub` claims. Tokens expire after 60 minutes by default.
- **Passwords**: bcrypt hashes. Policy requires at least 10 characters with upper case, lower case, and a digit.
- **No default credentials**: no admin password is shipped. Locally a random password is generated and written to `backend/data/initial_admin_credentials.txt` (delete after first login). In production/public/demo, `UFDR_ADMIN_PASSWORD` and `UFDR_JWT_SECRET` are required and startup fails without them.
- **RBAC**: `admin`, `investigator`, `analyst`, `visitor`. Roles are re-read from the database on every request. Mutating endpoints require `require_write_access`; `visitor` is blocked from all writes.
- **Case isolation**: every case-scoped endpoint checks that the caller is admin or the case owner. Legacy endpoints enforce the same checks and never fall back to another user's case.
- **Login throttling**: per-email failed-login throttling plus per-IP login rate limit.
- **Rate limiting and body size**: in-memory per-process limits. Request bodies over `UFDR_MAX_UPLOAD_BYTES + 1 MiB` are rejected early.
- **Security headers**: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, strict CSP (`default-src 'self'`, no external fonts or scripts), `Cache-Control: no-store` on API responses, HSTS in non-local modes.
- **Upload safety**: streamed size cap, filename sanitization, unsupported format returns 415, ZIP traversal and symlink rejection, entry/size/compression-ratio/depth limits, defusedxml for XML, read-only immutable SQLite opens with quoted identifiers.
- **Untrusted evidence**: evidence text is never executed. The assistant strips and flags instruction-like patterns and cites records only.
- **Audit trail**: hash-linked events including case ID and target. `/api/audit/verify` checks the chain. Events cover login-independent actions such as case changes, uploads, verification, downloads, report generation, anomaly review, and user changes.
- **Encryption at rest (optional)**: Fernet encryption of stored evidence with a key from `UFDR_ENCRYPTION_KEY` or `<data_dir>/.evidence_key`. Default off; SHA-256 is always computed on the plaintext. Covered by `backend/tests/test_encryption.py`. Scope limit: evidence files only; SQLite records, entities, and reports are not encrypted.
- **Audit retention**: audit events are append-only and are not deleted when a case is archived or when a demo dataset is regenerated.

## Known limitations (read before deploying)

- The in-memory rate limiter and login throttle are per process and reset on restart. They are not shared across workers or instances.
- The local audit chain is tamper-evident, not tamper-proof. An actor with database access can rewrite the chain. External anchoring or write-once storage is not implemented.
- Encryption at rest is optional and off by default. It covers evidence files only; the database and reports stay plaintext. Key management is file or environment based; key rotation is not implemented, and a lost key means the stored evidence cannot be decrypted.
- SHA-256 verification proves the stored file matches the recorded hash. It does not prove the original acquisition was lawful or unaltered before upload.
- There is no multi-tenant isolation beyond case ownership, and no field-level database encryption.
- The optional Ollama integration sends evidence snippets to the configured local Ollama URL. Do not point it at a remote service unless that is permitted.
- No penetration test or third-party security audit has been done.
- Dependencies: `npm audit` showed 25 findings (dev/build toolchain) before `npm audit fix`; 0 findings remain. Python dependency audit runs in CI as a report only.
- No default admin credentials are shown in the UI. The login page reads `/api/auth/config` to decide whether sign-up is available.

## Historical credential in Git history

Commit `33861c6` contains a removed file `src/firebase.ts` with a Firebase web client configuration block: a 39-character `AIza...` API key, `authDomain`, `projectId` (`ufdr-analysis-739218`), `storageBucket`, `messagingSenderId`, and `appId`. It contains **no service-account private key, no administrative credential, and no client secret**. The file and the `firebase` dependency were removed on this branch; Git history was not rewritten.

Firebase web API keys are public client identifiers by design. Google does not treat them as secrets. Access is controlled by Firebase Security Rules and by API key restrictions (allowed APIs, allowed websites).

Read-only checks on 2026-12-30 (no project data was read):

- The old default hosting domain `ufdr-analysis-739218.firebaseapp.com` still answered over HTTPS.
- The key received HTTP 403 (`ACCESS_DENIED`) from the unrelated Google Books API, which suggests the key has API restrictions.

Remaining concern: Firebase Security Rules and the exact key restrictions could not be checked without console access to the old project. If the project is unused, delete it in the Firebase console, or restrict the key to the app's domains and only the needed APIs. The `.gitleaks.toml` allowlist covers only commit `33861c6`; all other commits are scanned normally.

## Safe deployment checklist

1. Set `UFDR_ENV=production` (or `public`/`demo`), a random `UFDR_JWT_SECRET` (32+ chars), and `UFDR_ADMIN_PASSWORD`.
2. Serve over HTTPS behind a reverse proxy. Do not expose uvicorn directly to the internet.
3. Keep `UFDR_ALLOW_SELF_REGISTRATION=false` unless you intend open registration.
4. In public demo mode set `UFDR_DEMO_MODE=true`, `UFDR_VISITOR_PASSWORD`, and use only synthetic data.
5. Delete `backend/data/initial_admin_credentials.txt` if it exists.
6. Back up evidence and the database; restrict file permissions to the service user.
7. Review `docs/THREAT_MODEL.md` and `docs/DEPLOYMENT.md`.

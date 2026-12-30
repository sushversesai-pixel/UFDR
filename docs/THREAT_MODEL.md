# Threat Model

## Scope

UFDR Sentinel processes untrusted evidence files and serves a local or internet-facing demo interface. This document lists the main threats, current mitigations, and remaining risk. It is a design review, not a penetration test report.

## Assets

- Evidence files and parsed records (may contain personal or sensitive data).
- User accounts, password hashes, JWT signing secret.
- Audit trail integrity and report hashes.
- Server filesystem and database.
- Availability of the demo service and rate limits.

## Trust boundaries

- Browser to API: untrusted input. All endpoints require JWT except `/health`, `/ready`, `/api/auth/config`, `/api/auth/login`, and `/api/auth/register` (when registration is enabled).
- Uploaded files and their contents: untrusted data. Treated as data only, never executed.
- Local operator with filesystem and database access: trusted for the local model. The audit chain is not designed to stop this actor.
- Optional Ollama endpoint: local service controlled by the operator.

## Threats and mitigations

| Threat | Mitigation | Remaining risk |
| --- | --- | --- |
| Default admin credentials | No password shipped. Random local password in a file, or required env var in public modes. | Operator may set a weak password if policy is bypassed in env (policy still enforced at bootstrap). |
| Broken access control across cases | `get_case_or_404` on every case endpoint; legacy `/query` fixed to require `case_id`; role read from DB each request. | No sharing or delegation feature. Admin can read all cases. |
| Read-only demo visitor mutates data | `require_write_access` on all mutations; visitor cannot reach write pages in UI. | Direct API calls still get 403. |
| Brute force / credential stuffing | bcrypt, per-email failure throttle (8 failures in 5 minutes), per-IP login rate limit. | In-memory throttle resets on restart and is per process. |
| Token theft or forgery | HS256 with `iss`, `aud`, `exp`, `jti`, `sub`. Token in localStorage. | No refresh/revocation list; token valid until expiry (60 minutes). XSS would expose tokens. CSP limits XSS surface. |
| XSS via evidence content | React escapes text; CSP forbids inline scripts and external sources. | `style-src 'unsafe-inline'` is needed by the UI. |
| Path traversal in uploads | Filename sanitization, case-scoped directory. | None known in this path. |
| Zip bomb / archive abuse | Entry count, extracted size, compression ratio, nesting depth limits, symlink rejection, extraction inside resolved case directory. | CPU time for highly nested archives is not hard-limited (`UFDR_PARSER_TIMEOUT_SECONDS` is currently not enforced as a wall-clock timer). |
| XXE / entity expansion | XML parsed with `defusedxml`. | None known. |
| Malicious SQLite evidence | Opened read-only and immutable, `query_only` and `trusted_schema=OFF`, identifiers quoted. | Very large tables are capped by record limit. |
| Oversized uploads / body | Early body size check and streamed limit. | Reverse proxy limits should also be set. |
| Prompt injection in evidence | Deterministic interpretation, injection patterns removed and flagged, explicit untrusted-data notice; no tool execution by the assistant. | Pattern list is not exhaustive; an optional LLM could still be influenced within the prompt. |
| Data at rest exposure | Optional Fernet encryption for evidence files; SHA-256 on plaintext. Encrypted download returns 409 on decrypt failure. | Off by default. Only evidence files are encrypted; SQLite records, entities, and reports are plaintext. Key file sits next to data unless env key is used. No key rotation; a lost key blocks decryption. |
| Audit log tampering | Hash-linked chain with verify endpoint. Events are not deleted on archive or demo regeneration. | Privileged DB actor can recompute the chain. No external anchoring. |
| Report tampering | Report SHA-256 stored in DB; download sends `X-Report-SHA256`. | Recipient must verify the hash out of band. |
| Public demo resource abuse | Demo mode restricts generation to admins, disables large dataset generation, stricter assistant rate limit; lightweight mode avoids model downloads; Render free plan has 512 MB and an ephemeral disk. | Single-process in-memory limits; no global quotas; free instance sleeps when idle. |
| Model or package supply chain | Pinned requirements, CI dependency audit report, secret scan. `npm audit fix` resolved all 25 findings (0 remain). | Python audits are report-only; new advisories can appear at any time. |

## Out of scope

- Lawful acquisition and chain of custody for the original device. UFDR Sentinel starts after an authorized export exists.
- Multi-user real-time collaboration, tenant isolation, and external identity providers (SSO/OIDC).
- High availability, horizontal scaling, and distributed rate limiting.
- Malware analysis of uploaded binaries (they are rejected unless they parse as a supported format).

## Review triggers

Re-review this model if you add: a new parser, file type, external API, remote LLM, refresh tokens, sharing, or a multi-worker deployment.

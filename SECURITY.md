# Security Policy

## Reporting
Report vulnerabilities privately to the project owner.

## Security Model
- JWT-based authentication with bcrypt password hashing.
- Server-side RBAC (admin, investigator, analyst).
- Case-level authorization on every endpoint.
- Rate limiting per client.
- Security headers (X-Content-Type-Options, X-Frame-Options, Referrer-Policy).
- ZIP bomb, path traversal, and oversized upload protection.
- XML parsed with defusedxml.
- Parameterized database queries via SQLAlchemy.
- Audit events are hash-linked; `GET /api/audit/verify` checks the chain.

## Threat Model / Limitations
- Hashing does not guarantee immutability or legal admissibility.
- No encryption at rest is implemented.
- Local default admin credentials must be changed for any shared deployment.
- Evidence content is treated as untrusted data by the assistant.

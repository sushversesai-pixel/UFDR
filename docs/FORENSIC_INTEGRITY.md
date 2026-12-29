# Forensic Integrity

This document explains what integrity guarantees the system provides and what it does not.

## Evidence hashing

- On upload, the plaintext bytes are hashed with SHA-256 and stored on the evidence row (`file_hash`).
- If encryption at rest is enabled, the stored file is encrypted after the plaintext hash is computed. Verification decrypts to plaintext and hashes the plaintext, so the hash is comparable across both modes.
- The original filename, size, format, uploader ID, device ID, ingestion timestamp, and source format are stored.
- Duplicate uploads are detected by hash and recorded with `duplicate_of`.
- The evidence list does not claim integrity before verification: `integrity_status` is `"not_verified"`. Calling `GET /api/cases/{case_id}/evidence/{id}/verify` recomputes the hash, records an `integrity_verified` audit event with stored and current hash, and returns `intact: true/false`. A missing file returns `intact: false` with `current_hash: null`.
- `GET /api/cases/{case_id}/evidence/{id}/download` returns the original file and sets `X-Evidence-SHA256` to the stored hash.

## What hashing does not prove

- It does not prove the file was unaltered before upload.
- It does not prove lawful acquisition.
- It is not a certification of legal admissibility.
- The hash record lives in the same local database the system uses; a privileged actor could alter both the file and the database row if no external anchor exists.

## Optional encryption at rest

- Enable with `UFDR_ENCRYPT_EVIDENCE_AT_REST=true`.
- Key comes from `UFDR_ENCRYPTION_KEY` or a generated `<data_dir>/.evidence_key` (gitignored).
- Format uses Fernet with the magic prefix `UFDRENC1\x00`.
- Default is off. Key rotation and hardware-backed key storage are not implemented.
- Verified behaviour (`backend/tests/test_encryption.py`): the stored evidence file is encrypted, the plaintext is not in the file, the SHA-256 of the plaintext is unchanged, verify and download return the original bytes, parsing uses a temporary plaintext file that is removed, logs do not contain evidence text, another user gets 403, duplicate detection works, a wrong key gives `intact: false` and download returns HTTP 409, and a corrupted ciphertext is detected.
- Scope limit: **only stored evidence files are encrypted.** Normalized records, entities, anomaly and location rows, reports, and the SQLite database stay plaintext. Protection against someone with database access needs full-disk encryption or a separate database encryption layer.
- If the key file is lost or replaced, the stored files cannot be decrypted. Keep a safe offline copy of the key.

## Timestamps

- The original timestamp string is kept in `timestamp_original`.
- When the source includes a timezone, normalized UTC is stored and the timezone is kept. Timeline marks it `verified_timezone`.
- When the source has no timezone, the system does not invent one: `timezone` stays null, ordering uses UTC, and records are marked `assumed_utc`. Location events expose `timezone_assumed`. Unparseable timestamps are counted and excluded from timeline and map.
- Implausible-time flags (for example impossible travel) can be caused by timezone assumptions; each flag includes that uncertainty.

## Audit trail

- Every stored event includes a chain hash over the previous hash, event payload, case ID, actor, target type, and target ID.
- `GET /api/audit/verify` recomputes the whole chain and reports `valid`, `event_count`, and `broken_event_ids`.
- `GET /api/cases/{case_id}/audit` returns the case trail; `GET /api/audit/recent` is scoped to the caller's cases unless admin.
- Events are recorded for: login-independent actions such as case create/update/archive, note added, upload, integrity verification, download, search index rebuild, anomaly detection and review, report generation and download, demo dataset generation, integration config changes, and user management.

Audit events are append-only in normal use and are not deleted when a case is archived. When the synthetic demo generator replaces an existing demo case for the same seed, it reuses the case row and removes only derived data (evidence, records, entities, anomalies, notes, bookmarks, reports, devices), so prior audit events stay attached and the hash chain stays valid. This is covered by `test_demo_regeneration_keeps_audit_chain_valid`.

Limitations: the chain is local and tamper-evident only. There is no write-once media, signing key separation, or external timestamp authority. The database owner can rebuild the chain.

## Traceability in analysis

- Every search result carries record ID, evidence ID, source, source locator, timestamp status, relevance score, keyword/semantic components, and a short match explanation.
- Assistant answers carry citations with record ID, evidence ID, source locator, snippet, and relevance score. If no record supports the answer, it returns an insufficient-evidence response. Evidence snippets are cleaned of instruction-like text before display or optional LLM use.
- Anomalies link to record IDs and evidence IDs and state method, score, baseline, and limits.
- Impossible-travel flags link to both records, both evidence IDs, both source locators, distance, time, speed, and threshold.
- Graph edges come from sender/recipient pairs and entity co-occurrence in the same record.

## Reports

Report formats: PDF, DOCX, JSON, CSV.

Each report includes:
- case metadata and generation time,
- evidence inventory with filenames, sizes, formats, and SHA-256 hashes,
- record sections with references (record ID and source locator),
- confirmed anomalies listed separately from analyst annotations (notes and bookmarks),
- audit chain validity and event count,
- explicit limitations.

Each generated report's SHA-256 is stored and returned in `X-Report-SHA256` on download, with `report_generated` and `report_downloaded` audit events.

## Analyst annotations

Notes and bookmarks are stored separately from evidence records and labeled `annotation: true`. Reports keep them in a separate section so analyst input is never confused with extracted evidence.

## Verification checklist for an analyst

1. Open Evidence Vault and run **Verify SHA-256** for each file. Check `intact`.
2. Compare the stored SHA-256 with your acquisition record if one exists.
3. Check the Audit Trail and run chain verification.
4. Review timeline and location entries marked timezone-assumed.
5. Before using a finding, open the cited record and its evidence file.

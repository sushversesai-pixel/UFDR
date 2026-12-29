# Parser Compatibility

UFDR Sentinel does not ship a native Cellebrite UFDR binary reader. It accepts structured exports and archives that contain structured records. Unsupported files are rejected with HTTP 415.

## Supported formats

| Format | Extensions / detection | Parsing |
| --- | --- | --- |
| CSV | `.csv` | `csv.DictReader`, UTF-8 with BOM tolerance, header row required |
| JSON | `.json`, or content starting with JSON-like data | List of objects, or first list value in an object, or single object |
| XML | `.xml`, or content starting with `<` / `<?xml` | `defusedxml.ElementTree`. Each child of the root becomes a record with attributes, text, and one level of sub-elements |
| SQLite | `.db`, `.sqlite`, `.sqlite3`, or `SQLite format 3` header | Read-only immutable open, every user table, up to `UFDR_MAX_RECORDS_PER_FILE` rows total. Binary values are shown as hex prefix |
| ZIP | `.zip` | Recursively extracts supported files up to `UFDR_MAX_ZIP_DEPTH`, max entries, extracted size, and compression ratio |

## Safety limits (environment variables)

| Setting | Default | Effect |
| --- | --- | --- |
| `UFDR_MAX_UPLOAD_BYTES` | 104857600 (100 MiB) | Upload body cap |
| `UFDR_MAX_EXTRACTED_BYTES` | 314572800 (300 MiB) | Total extracted archive size |
| `UFDR_MAX_ARCHIVE_ENTRIES` | 5000 | Max entries in one ZIP |
| `UFDR_MAX_COMPRESSION_RATIO` | 100 | Rejects archive when uncompressed/compressed exceeds this |
| `UFDR_MAX_ZIP_DEPTH` | 2 | Nested archive depth |
| `UFDR_MAX_RECORDS_PER_FILE` | 200000 | Record cap per evidence file |

ZIP entries with absolute paths, drive letters, `..`, null bytes, or symlink mode are rejected. XML with external entities or DTDs is rejected by defusedxml.

## Field mapping

The ingestion normalizer maps common field names to the unified record model. Missing fields stay empty; missing timezone stays `None`.

| Unified field | Common source keys |
| --- | --- |
| `record_type` | `type`, `record_type`, `kind`, `category` (default `event`; normalized to `message`, `call`, `location`, `contact`, `event`) |
| `sender` | `sender`, `from`, `from_address`, `source_number`, `caller`, `author` |
| `recipient` | `recipient`, `to`, `to_address`, `destination_number`, `callee` |
| `content` | `content`, `body`, `text`, `message`, `snippet` |
| `timestamp` | `timestamp`, `time`, `date`, `datetime`, `timestamp_utc`, `sent_at`, `created_at` |
| `timezone` | `timezone`, `tz`, `time_zone` |
| `latitude` / `longitude` | `latitude`/`lat`, `longitude`/`lon`/`lng`; also nested `location` object with these keys |
| `location_name` | `location` string, `location_name`, `address`, `place`, `description` |
| `source` | `source`, `app`, `service`, `provider`, `source_app` |
| `source_locator` | `source_locator`, `locator`, `record_ref`, `id`, or generated row/table reference |

If the exact keys differ, the record is still stored as an `event` with available text so it can be searched. Check `Evidence Explorer` after upload to confirm field mapping for your export. Add normalizer aliases in `backend/app/services/ingestion.py` if your export uses other keys.

## Not supported

- Native encrypted or proprietary UFDR/Cellebrite binary containers.
- Password-protected archives.
- Email containers such as PST/MBOX/EML, images, and chat database schemas (SQLite files are read generically table by table).
- OCR or media transcription.
- Exact preservation of nested XML structure beyond one level of sub-elements.

## Compatibility notes

- Timestamps without timezone are kept without timezone (see `FORENSIC_INTEGRITY.md`).
- CSV row values are always strings until normalized.
- ZIP files that contain unsupported members skip those members and continue with supported ones.
- Parser errors on a file mark the evidence `failed` with `processing_error`; the stored file and hash still exist.

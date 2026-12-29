"""Evidence ingestion, safety limits, integrity, timezone and encryption tests."""
from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from conftest import upload, SAMPLE_CSV
from app.config import get_settings


def test_upload_csv_valid(client, new_case, admin_headers):
    cid = new_case("CSV ingest")
    r = upload(client, admin_headers, cid, "data.csv", SAMPLE_CSV, "text/csv")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "completed"
    assert body["format"] == "csv"
    assert body["record_count"] == 3
    assert len(body["sha256"]) == 64
    assert body["duplicate_of"] is None


def test_upload_json_valid(client, new_case, admin_headers):
    cid = new_case("JSON ingest")
    content = json.dumps([
        {"type": "message", "sender": "a@x.com", "recipient": "b@x.com", "content": "hello", "timestamp": "2024-02-01T10:00:00Z"},
        {"type": "call", "sender": "+15550100", "recipient": "+15550200", "content": "Call duration 30", "timestamp": "2024-02-01T11:00:00Z"},
    ])
    r = upload(client, admin_headers, cid, "data.json", content, "application/json")
    assert r.status_code == 200
    assert r.json()["status"] == "completed" and r.json()["record_count"] == 2


def test_upload_xml_valid(client, new_case, admin_headers):
    cid = new_case("XML ingest")
    xml = ('<?xml version="1.0"?><records>'
           '<record type="message" sender="alice@example.com" recipient="bob@example.com" timestamp="2024-02-01T10:00:00Z">'
           '<content>Hello XML</content></record>'
           '<record type="call" sender="+15550111" recipient="+15550222" timestamp="2024-02-01T11:00:00Z">'
           '<content>Call log</content></record></records>')
    r = upload(client, admin_headers, cid, "data.xml", xml, "application/xml")
    assert r.status_code == 200
    assert r.json()["status"] == "completed" and r.json()["record_count"] == 2


def test_upload_sqlite_valid(client, new_case, admin_headers, tmp_path):
    cid = new_case("SQLite ingest")
    db_path = tmp_path / "sample.sqlite"
    conn = sqlite3.connect(db_path)
    conn.execute('CREATE TABLE messages (sender TEXT, recipient TEXT, content TEXT, timestamp TEXT)')
    conn.execute('INSERT INTO messages VALUES (?,?,?,?)', ("alice", "bob", "SQLite hello", "2024-03-01T10:00:00Z"))
    conn.commit()
    conn.close()
    r = upload(client, admin_headers, cid, "sample.sqlite", db_path.read_bytes())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "completed" and body["format"] == "sqlite" and body["record_count"] == 1


def test_upload_zip_valid(client, new_case, admin_headers):
    cid = new_case("ZIP ingest")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("messages.csv", "sender,recipient,content,timestamp\nA,B,zipped hello,2024-01-01T10:00:00Z\n")
        zf.writestr("extra.json", json.dumps([{"type": "message", "content": "json in zip", "timestamp": "2024-01-02T10:00:00Z"}]))
    r = upload(client, admin_headers, cid, "bundle.zip", buf.getvalue(), "application/zip")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "completed" and body["format"] == "zip" and body["record_count"] == 2


def test_malformed_json_marks_failed(client, new_case, admin_headers):
    cid = new_case("Bad JSON")
    r = upload(client, admin_headers, cid, "bad.json", "{not valid json", "application/json")
    assert r.status_code == 200
    assert r.json()["status"] == "failed"
    assert r.json()["record_count"] == 0
    assert r.json()["error"]


def test_malformed_csv_marks_failed_or_empty(client, new_case, admin_headers):
    cid = new_case("Bad CSV")
    r = upload(client, admin_headers, cid, "bad.csv", "", "text/csv")
    assert r.status_code == 400  # empty file rejected


def test_unsafe_xml_external_entity_rejected(client, new_case, admin_headers):
    cid = new_case("XXE")
    secret = Path(tempfile.gettempdir()) / "ufdr_xxe_probe.txt"
    secret.write_text("XXE_SECRET_PROBE", encoding="utf-8")
    xxe = ('<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///' + secret.as_posix() + '">]>'
           '<records><record><content>&xxe;</content></record></records>')
    r = upload(client, admin_headers, cid, "xxe.xml", xxe, "application/xml")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "failed" or body["record_count"] == 0
    # The probe content must never enter stored records.
    recs = client.get(f"/api/cases/{cid}/records", headers=admin_headers).json()
    assert "XXE_SECRET_PROBE" not in json.dumps(recs)


def test_unsupported_format_rejected(client, new_case, admin_headers):
    cid = new_case("Unsupported")
    r = upload(client, admin_headers, cid, "malware.exe", b"MZ\x90\x00binary", "application/octet-stream")
    assert r.status_code == 415


def test_empty_file_rejected(client, new_case, admin_headers):
    cid = new_case("Empty")
    assert upload(client, admin_headers, cid, "empty.csv", b"", "text/csv").status_code == 400


def test_duplicate_evidence_detected(client, new_case, admin_headers):
    cid = new_case("Duplicates")
    first = upload(client, admin_headers, cid, "a.csv", SAMPLE_CSV, "text/csv").json()
    second = upload(client, admin_headers, cid, "a_copy.csv", SAMPLE_CSV, "text/csv").json()
    assert first["duplicate_of"] is None
    assert second["duplicate_of"] == first["evidence_id"]
    assert second["record_count"] == 0
    # Records are not duplicated
    recs = client.get(f"/api/cases/{cid}/records", headers=admin_headers).json()
    assert recs["total"] == 3


def test_oversized_upload_rejected(client, new_case, admin_headers, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "max_upload_bytes", 64)
    cid = new_case("Oversize")
    r = upload(client, admin_headers, cid, "big.csv", "a,b\n" + "x" * 200, "text/csv")
    assert r.status_code == 413


def test_zip_path_traversal_blocked(client, new_case, admin_headers):
    cid = new_case("Zip slip")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../../evil.txt", "escaped")
    r = upload(client, admin_headers, cid, "slip.zip", buf.getvalue(), "application/zip")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "failed"
    assert "Unsafe archive path" in (body["error"] or "")
    # Nothing written outside the case extraction directory
    assert not (Path(get_settings().upload_dir).parent / "evil.txt").exists()


def test_zip_entry_limit_blocked(client, new_case, admin_headers, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "max_archive_entries", 2)
    cid = new_case("Zip entries")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for i in range(5):
            zf.writestr(f"f{i}.csv", "content\nx\n")
    r = upload(client, admin_headers, cid, "many.zip", buf.getvalue(), "application/zip")
    body = r.json()
    assert body["status"] == "failed"
    assert "too many entries" in (body["error"] or "").lower()


def test_zip_bomb_ratio_blocked(client, new_case, admin_headers):
    cid = new_case("Zip bomb")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("big.csv", "content\n" + ("A" * (5 * 1024 * 1024)) + "\n")
    r = upload(client, admin_headers, cid, "bomb.zip", buf.getvalue(), "application/zip")
    body = r.json()
    assert body["status"] == "failed"
    assert "compression ratio" in (body["error"] or "").lower() or "exceeds" in (body["error"] or "").lower()


def test_integrity_verify_and_tamper_detection(client, new_case, admin_headers):
    cid = new_case("Tamper")
    upload(client, admin_headers, cid, "t.csv", SAMPLE_CSV, "text/csv")
    evs = client.get(f"/api/cases/{cid}/evidence", headers=admin_headers).json()
    ev = evs[0]
    assert ev["integrity_status"] == "not_verified"  # never falsely claims verified
    r = client.get(f"/api/cases/{cid}/evidence/{ev['id']}/verify", headers=admin_headers)
    assert r.status_code == 200 and r.json()["intact"] is True
    # Tamper with the stored evidence file directly.
    stored = Path(ev["stored_path"]) if "stored_path" in ev else None
    from app.database import SessionLocal
    from app.models import Evidence
    db = SessionLocal()
    row = db.query(Evidence).filter(Evidence.id == ev["id"]).first()
    p = Path(row.stored_path)
    db.close()
    original = p.read_bytes()
    p.write_bytes(original + b"tampered")
    r = client.get(f"/api/cases/{cid}/evidence/{ev['id']}/verify", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["intact"] is False
    assert r.json()["current_hash"] != r.json()["stored_hash"]
    p.write_bytes(original)


def test_original_evidence_download_matches_upload(client, new_case, admin_headers):
    cid = new_case("Original bytes")
    raw = SAMPLE_CSV.encode("utf-8")
    r = upload(client, admin_headers, cid, "orig.csv", raw, "text/csv")
    eid = r.json()["evidence_id"]
    dl = client.get(f"/api/cases/{cid}/evidence/{eid}/download", headers=admin_headers)
    assert dl.status_code == 200
    assert dl.content == raw
    assert dl.headers.get("X-Evidence-SHA256") == hashlib.sha256(raw).hexdigest()
    recs = client.get(f"/api/cases/{cid}/records", headers=admin_headers).json()["records"]
    # Original content and normalized content are distinguishable.
    assert all("content" in rec and "normalized_content" in rec for rec in recs)


def test_timezone_preserved_and_not_silently_invented(client, new_case, admin_headers):
    cid = new_case("Timezone")
    csv = ("sender,content,timestamp\nA,with zone,2024-05-01T10:00:00Z\n"
           "B,without zone,2024-05-01 10:00:00\n")
    upload(client, admin_headers, cid, "tz.csv", csv, "text/csv")
    recs = client.get(f"/api/cases/{cid}/records", headers=admin_headers).json()["records"]
    by_sender = {r["sender"]: r for r in recs}
    assert by_sender["A"]["timestamp_original"] == "2024-05-01T10:00:00Z"
    assert by_sender["A"]["timezone"] is not None
    assert by_sender["B"]["timestamp_original"] == "2024-05-01 10:00:00"
    assert by_sender["B"]["timezone"] is None
    timeline = client.get(f"/api/cases/{cid}/timeline", headers=admin_headers).json()
    statuses = {e["sender"]: e["timestamp_status"] for e in timeline["events"]}
    assert statuses["A"] == "verified_timezone"
    assert statuses["B"] == "assumed_utc"


def test_unparseable_timestamp_kept_original(client, new_case, admin_headers):
    cid = new_case("Bad timestamp")
    csv = "sender,content,timestamp\nA,event,not-a-date\n"
    upload(client, admin_headers, cid, "badts.csv", csv, "text/csv")
    recs = client.get(f"/api/cases/{cid}/records", headers=admin_headers).json()["records"]
    assert recs[0]["timestamp_original"] == "not-a-date"
    assert recs[0]["timestamp_utc"] is None
    timeline = client.get(f"/api/cases/{cid}/timeline", headers=admin_headers).json()
    assert timeline["total"] == 0 and timeline["unparsed_timestamp_count"] == 1


def test_optional_encryption_at_rest(client, new_case, admin_headers, monkeypatch, tmp_path):
    s = get_settings()
    monkeypatch.setattr(s, "encrypt_evidence_at_rest", True)
    cid = new_case("Encrypted")
    secret_marker = "PLAINTEXT_MARKER_XYZ"
    raw = f"sender,content,timestamp\nA,{secret_marker},2024-01-01T10:00:00Z\n".encode()
    r = upload(client, admin_headers, cid, "enc.csv", raw, "text/csv")
    assert r.status_code == 200, r.text
    eid = r.json()["evidence_id"]
    assert r.json()["status"] == "completed"
    from app.database import SessionLocal
    from app.models import Evidence
    from app.services.crypto_service import is_encrypted_file
    db = SessionLocal()
    stored = db.query(Evidence).filter(Evidence.id == eid).first().stored_path
    db.close()
    assert is_encrypted_file(stored)
    assert secret_marker.encode() not in Path(stored).read_bytes()
    # Integrity check decrypts and verifies plaintext hash
    assert client.get(f"/api/cases/{cid}/evidence/{eid}/verify", headers=admin_headers).json()["intact"] is True
    # Download returns original plaintext
    dl = client.get(f"/api/cases/{cid}/evidence/{eid}/download", headers=admin_headers)
    assert dl.content == raw
    # Records were parsed correctly
    recs = client.get(f"/api/cases/{cid}/records", headers=admin_headers).json()["records"]
    assert secret_marker in recs[0]["content"]


def test_records_pagination_and_filters(client, new_case, admin_headers):
    cid = new_case("Paging")
    upload(client, admin_headers, cid, "p.csv", SAMPLE_CSV, "text/csv")
    r = client.get(f"/api/cases/{cid}/records?limit=1&offset=1", headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 3 and body["limit"] == 1 and body["offset"] == 1 and len(body["records"]) == 1
    only_msgs = client.get(f"/api/cases/{cid}/records?record_type=message", headers=admin_headers).json()
    assert only_msgs["total"] == 3


def test_entity_normalization_and_dedup(client, new_case, admin_headers):
    cid = new_case("Entity norm")
    csv = ("sender,content,timestamp\nA,Mail ALICE@Example.com now,2024-01-01T10:00:00Z\n"
           "B,Again alice@example.com,2024-01-02T10:00:00Z\n")
    upload(client, admin_headers, cid, "ents.csv", csv, "text/csv")
    ents = client.get(f"/api/cases/{cid}/entities?entity_type=email", headers=admin_headers).json()
    assert len(ents) == 1
    assert ents[0]["normalized_value"] == "alice@example.com"
    assert ents[0]["frequency"] == 2
    assert len(ents[0]["record_ids"]) == 2

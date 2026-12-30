"""Report correctness, traceability, and audit chain tamper detection tests."""
from __future__ import annotations

import csv
import io
import json
import zipfile

from conftest import upload, SAMPLE_CSV


def _case_with_content(client, admin_headers, new_case, name="Report case"):
    cid = new_case(name)
    up = upload(client, admin_headers, cid, "r.csv", SAMPLE_CSV, "text/csv")
    assert up.status_code == 200
    ev = client.get(f"/api/cases/{cid}/evidence", headers=admin_headers).json()[0]
    client.post(f"/api/cases/{cid}/notes?content=Analyst+note+not+evidence", headers=admin_headers)
    client.post(f"/api/cases/{cid}/anomalies/detect", headers=admin_headers)
    anomalies = client.get(f"/api/cases/{cid}/anomalies", headers=admin_headers).json()
    assert anomalies
    client.put(f"/api/cases/{cid}/anomalies/{anomalies[0]['id']}/review?status=confirmed", headers=admin_headers)
    return cid, ev, anomalies[0]


def test_pdf_report_valid_and_traceable(client, admin_headers, new_case):
    cid, ev, anomaly = _case_with_content(client, admin_headers, new_case)
    r = client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "report_type": "investigation", "format": "pdf"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    rid = r.json()["id"]
    dl = client.get(f"/api/cases/{cid}/reports/{rid}/download", headers=admin_headers)
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF-")
    assert b"%%EOF" in dl.content[-64:]
    assert dl.headers.get("X-Report-SHA256") == r.json()["file_hash"]
    # Report audit event recorded
    events = client.get(f"/api/cases/{cid}/audit", headers=admin_headers).json()
    assert any(e["event_type"] == "report_generated" for e in events)
    assert any(e["event_type"] == "report_downloaded" for e in events)


def test_docx_report_valid(client, admin_headers, new_case):
    cid, ev, _ = _case_with_content(client, admin_headers, new_case, "DOCX case")
    r = client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "docx"}, headers=admin_headers)
    assert r.status_code == 200
    dl = client.get(f"/api/cases/{cid}/reports/{r.json()['id']}/download", headers=admin_headers)
    assert dl.content[:2] == b"PK"
    from docx import Document
    doc = Document(io.BytesIO(dl.content))
    text = "\n".join(p.text for p in doc.paragraphs)
    with zipfile.ZipFile(io.BytesIO(dl.content)) as zf:
        assert "word/document.xml" in zf.namelist()
    assert ev["sha256"] in text  # evidence hash reference present
    assert "investigator annotation" in text.lower()
    assert "not a certified forensic" in text.lower()


def test_json_report_references_and_annotations(client, admin_headers, new_case):
    cid, ev, anomaly = _case_with_content(client, admin_headers, new_case, "JSON case")
    r = client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "json"}, headers=admin_headers)
    assert r.status_code == 200
    dl = client.get(f"/api/cases/{cid}/reports/{r.json()['id']}/download", headers=admin_headers)
    data = json.loads(dl.content)
    assert data["case"]["case_id"] == cid
    assert data["evidence"][0]["sha256"] == ev["sha256"]
    assert len(data["records"]) == 3
    for rec in data["records"]:
        assert rec["evidence_id"] == ev["id"]
        assert "record_id" in rec and "source_locator" in rec and "timestamp_original" in rec
        assert rec["timestamp_status"] in ("verified_timezone", "assumed_utc")
    assert any(a["review_status"] == "confirmed" and a["id"] == anomaly["id"] for a in data["anomalies"])
    assert data["annotations"] and data["annotations"][0]["label"].startswith("Investigator annotation")
    assert "global_chain_valid" in data["audit"]
    assert "not a certified forensic" in data["scope_limitations"].lower()
    assert data["records"][0]["timestamp_original"] is not None


def test_csv_report_correctness(client, admin_headers, new_case):
    cid, ev, _ = _case_with_content(client, admin_headers, new_case, "CSV report")
    r = client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "csv"}, headers=admin_headers)
    assert r.status_code == 200
    dl = client.get(f"/api/cases/{cid}/reports/{r.json()['id']}/download", headers=admin_headers)
    rows = list(csv.DictReader(io.StringIO(dl.content.decode("utf-8"))))
    assert len(rows) == 3
    for row in rows:
        assert row["case_id"] == cid
        assert row["evidence_id"] == str(ev["id"])
        assert row["evidence_sha256"] == ev["sha256"]
        assert row["record_id"]
        assert row["source_locator"] is not None
        assert row["timestamp_original"]


def test_report_rejects_bad_format_and_type(client, admin_headers, new_case):
    cid = new_case("Bad report")
    assert client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "exe"}, headers=admin_headers).status_code == 400
    assert client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "pdf", "report_type": "bogus"}, headers=admin_headers).status_code == 400


def test_report_list_and_download_events(client, admin_headers, new_case):
    cid = new_case("List reports")
    r = client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "json"}, headers=admin_headers)
    assert r.status_code == 200
    listed = client.get(f"/api/cases/{cid}/reports", headers=admin_headers).json()
    assert any(x["id"] == r.json()["id"] for x in listed)
    assert client.get(f"/api/cases/{cid}/reports/999999/download", headers=admin_headers).status_code == 404


def test_audit_case_events_and_chain_valid(client, admin_headers, new_case):
    cid = new_case("Audit case")
    up = upload(client, admin_headers, cid, "a.csv", SAMPLE_CSV, "text/csv")
    eid = up.json()["evidence_id"]
    client.get(f"/api/cases/{cid}/evidence/{eid}/verify", headers=admin_headers)
    events = client.get(f"/api/cases/{cid}/audit", headers=admin_headers).json()
    types = [e["event_type"] for e in events]
    assert "case_created" in types
    assert "evidence_ingested" in types
    assert "integrity_verified" in types
    for e in events:
        assert e["event_hash"] and e["prev_hash"]
    v = client.get("/api/audit/verify", headers=admin_headers).json()
    assert v["valid"] is True
    assert "limitations" in v and "privileged" in v["limitations"].lower()


def test_demo_regeneration_keeps_audit_chain_valid(client, admin_headers):
    for _ in range(2):
        r = client.post("/api/demo/generate", json={"size": "small", "seed": 909}, headers=admin_headers)
        assert r.status_code == 200, r.text
    v = client.get("/api/audit/verify", headers=admin_headers).json()
    assert v["valid"] is True
    # The previous demo events are kept, not deleted.
    from app.database import SessionLocal
    from app.models import AuditEvent
    db = SessionLocal()
    try:
        kept = db.query(AuditEvent).filter(AuditEvent.event_type == "demo_dataset_generated").all()
        assert len(kept) >= 2
    finally:
        db.close()


def test_audit_tamper_detected_and_restorable(client, admin_headers, new_case):
    from app.database import SessionLocal
    from app.models import AuditEvent
    cid = new_case("Audit tamper")
    client.post(f"/api/cases/{cid}/notes?content=note", headers=admin_headers)
    events = client.get(f"/api/cases/{cid}/audit", headers=admin_headers).json()
    target = events[-1]
    db = SessionLocal()
    row = db.query(AuditEvent).filter(AuditEvent.id == target["id"]).first()
    original_type = row.event_type
    row.event_type = "tampered_type"
    db.commit()
    try:
        v = client.get("/api/audit/verify", headers=admin_headers).json()
        assert v["valid"] is False
        assert target["id"] in v["broken_event_ids"]
    finally:
        row = db.query(AuditEvent).filter(AuditEvent.id == target["id"]).first()
        row.event_type = original_type
        db.commit()
        db.close()
    v2 = client.get("/api/audit/verify", headers=admin_headers).json()
    assert v2["valid"] is True


def test_audit_details_tamper_detected(client, admin_headers, new_case):
    from app.database import SessionLocal
    from app.models import AuditEvent
    cid = new_case("Audit details tamper")
    client.post(f"/api/cases/{cid}/notes?content=note", headers=admin_headers)
    target = client.get(f"/api/cases/{cid}/audit", headers=admin_headers).json()[-1]
    db = SessionLocal()
    row = db.query(AuditEvent).filter(AuditEvent.id == target["id"]).first()
    original = row.details_json
    row.details_json = json.dumps({"hacked": True})
    db.commit()
    try:
        v = client.get("/api/audit/verify", headers=admin_headers).json()
        assert v["valid"] is False and target["id"] in v["broken_event_ids"]
    finally:
        row = db.query(AuditEvent).filter(AuditEvent.id == target["id"]).first()
        row.details_json = original
        db.commit()
        db.close()
    assert client.get("/api/audit/verify", headers=admin_headers).json()["valid"] is True


def test_audit_recent_is_case_scoped(client, make_user, new_case):
    a = make_user("investigator")
    b = make_user("investigator")
    cid = new_case("Private audit case", a["headers"])
    client.post(f"/api/cases/{cid}/notes?content=private_note", headers=a["headers"])
    events_b = client.get("/api/audit/recent", headers=b["headers"]).json()
    # User B must not see User A's case events.
    for e in events_b:
        assert e.get("case_id") is None or e["case_id"] != client.get(f"/api/cases/{cid}", headers=a["headers"]).json()["id"]

"""Public demo restrictions and full end-to-end workflow tests."""
from __future__ import annotations

import io
import zipfile

from conftest import upload, SAMPLE_CSV, login
from app.config import get_settings


def test_demo_generate_and_status(client, admin_headers):
    r = client.post("/api/demo/generate", json={"size": "small", "seed": 301}, headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["case_id"] == "DEMO-301-SMALL" and body["records"] > 0
    case = client.get(f"/api/cases/{body['case_id']}", headers=admin_headers).json()
    assert case["archived"] is False and case["owner_id"] is not None
    status = client.get("/api/demo/status", headers=admin_headers).json()
    assert status["demo_mode"] is False
    assert "ai_mode" in status and "lightweight_mode" in status
    cases = client.get("/api/demo/cases", headers=admin_headers).json()
    assert any(c["case_id"] == body["case_id"] and c["synthetic"] for c in cases)


def test_public_demo_visitor_restrictions(client, admin_headers, make_user, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "demo_mode", True)
    visitor = make_user("visitor")
    vh = visitor["headers"]

    # Visitor cannot generate demo data, upload, create cases, or modify anything.
    assert client.post("/api/demo/generate", json={"size": "small", "seed": 5}, headers=vh).status_code == 403
    assert client.post("/api/cases", json={"title": "v"}, headers=vh).status_code == 403
    admin_cid = "DEMO-301-SMALL"
    # Even if the admin demo case exists, visitor is isolated from it.
    if client.get(f"/api/cases/{admin_cid}", headers=admin_headers).status_code == 200:
        assert client.get(f"/api/cases/{admin_cid}", headers=vh).status_code == 403
        assert client.get(f"/api/cases/{admin_cid}/search?q=transfer", headers=vh).status_code == 403
        assert client.post(f"/api/cases/{admin_cid}/assistant/ask", json={"question": "transfer"}, headers=vh).status_code == 403

    # Give the visitor a synthetic case directly (as bootstrap would in demo mode).
    from app.database import SessionLocal
    from app.models import User
    from app.services.synthetic_data import generate_case
    db = SessionLocal()
    u = db.query(User).filter(User.email == visitor["email"]).first()
    generated = generate_case(db, u, size="small", seed=302, case_id="PUBLIC-TEST-DEMO", title="Public demo")
    db.close()
    cid = generated["case_id"]

    assert client.get(f"/api/cases/{cid}", headers=vh).status_code == 200
    assert client.get(f"/api/cases/{cid}/evidence", headers=vh).status_code == 200
    assert client.get(f"/api/cases/{cid}/search?q=transfer", headers=vh).status_code == 200
    tm = client.get(f"/api/cases/{cid}/timeline", headers=vh)
    assert tm.status_code == 200 and tm.json()["total"] > 0
    assert client.get(f"/api/cases/{cid}/graph", headers=vh).status_code == 200
    assert client.get(f"/api/cases/{cid}/anomalies", headers=vh).status_code == 200
    assert client.get(f"/api/cases/{cid}/locations", headers=vh).status_code == 200
    # Read-only: mutating actions blocked
    assert upload(client, vh, cid, "x.csv", SAMPLE_CSV, "text/csv").status_code == 403
    assert client.post(f"/api/cases/{cid}/anomalies/detect", headers=vh).status_code == 403
    assert client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "pdf"}, headers=vh).status_code == 403
    assert client.post(f"/api/cases/{cid}/notes?content=x", headers=vh).status_code == 403
    assert client.put(f"/api/cases/{cid}", json={"title": "x"}, headers=vh).status_code == 403
    # Assistant is read-only POST and is allowed.
    assert client.post(f"/api/cases/{cid}/assistant/ask", json={"question": "transfer"}, headers=vh).status_code == 200
    # Visitor cannot access admin system endpoints.
    assert client.get("/api/system/status", headers=vh).status_code == 403
    assert client.get("/api/users", headers=vh).status_code == 403
    # Auth config exposes demo mode.
    assert client.get("/api/auth/config").json()["demo_mode"] is True


def test_first_admin_bootstrap_has_no_hardcoded_default(monkeypatch, tmp_path):
    """Bootstrap must reject missing password in public mode and generate random locally."""
    from app.services import bootstrap
    from app.config import get_settings
    s = get_settings()

    # Public mode requires explicit password: simulate an empty admin table.
    class FakeQuery:
        def filter(self, *a, **k):
            return self
        def count(self):
            return 0

    class FakeDB:
        def query(self, *a, **k):
            return FakeQuery()
        def close(self):
            pass

    class FakeSettings:
        data_dir = tmp_path
        admin_email = ""
        admin_password = ""
        admin_name = "Admin"
        is_public = True
        visitor_email = "visitor@demo.local"
        visitor_password = ""
        demo_mode = False

    monkeypatch.setattr(bootstrap, "settings", FakeSettings())
    monkeypatch.setattr(bootstrap, "SessionLocal", lambda: FakeDB())
    try:
        bootstrap.ensure_first_admin()
        raised = False
    except RuntimeError as exc:
        raised = "UFDR_ADMIN_PASSWORD" in str(exc)
    assert raised, "Production bootstrap must refuse to start without an explicit admin password"
    assert "ChangeMe!" not in open(bootstrap.__file__, encoding="utf-8").read()
    assert "ChangeMe!" not in open(bootstrap.__file__.replace("services\\bootstrap.py", "routers\\auth.py").replace("services/bootstrap.py", "routers/auth.py"), encoding="utf-8").read()


def test_full_investigation_workflow(client, admin_headers):
    # 1. create case
    r = client.post("/api/cases", json={"title": "Workflow Case", "description": "E2E", "priority": "high"}, headers=admin_headers)
    assert r.status_code == 200
    cid = r.json()["case_id"]
    # 2. add device
    r = client.post(f"/api/cases/{cid}/devices?name=Phone+A&device_type=mobile", headers=admin_headers)
    assert r.status_code == 200
    dev_id = r.json()["id"]
    # 3. upload a ZIP with CSV + JSON
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("messages.csv", SAMPLE_CSV)
        zf.writestr("events.json", '[{"type":"location","content":"New York","timestamp":"2024-01-02T10:00:00Z","latitude":40.7128,"longitude":-74.0060},{"type":"location","content":"Los Angeles","timestamp":"2024-01-02T10:30:00Z","latitude":34.0522,"longitude":-118.2437}]')
    r = client.post(f"/api/cases/{cid}/evidence/upload",
                    files={"file": ("bundle.zip", buf.getvalue(), "application/zip")},
                    data={"device_id": str(dev_id)}, headers=admin_headers)
    assert r.status_code == 200, r.text
    eid = r.json()["evidence_id"]
    assert r.json()["status"] == "completed" and r.json()["record_count"] == 5
    # 4. verify integrity
    v = client.get(f"/api/cases/{cid}/evidence/{eid}/verify", headers=admin_headers).json()
    assert v["intact"] is True
    # 5. search
    s = client.get(f"/api/cases/{cid}/search?q=financial+transfer", headers=admin_headers).json()
    assert s["total"] >= 1 and s["ai_mode"] == "keyword-only"
    # 6. assistant
    a = client.post(f"/api/cases/{cid}/assistant/ask", json={"question": "Show messages about transfer"}, headers=admin_headers).json()
    assert a["citations"] and a["notice"]
    # 7. timeline
    t = client.get(f"/api/cases/{cid}/timeline", headers=admin_headers).json()
    assert t["total"] == 5
    assert [e["timestamp_utc"] for e in t["events"]] == sorted(e["timestamp_utc"] for e in t["events"])
    # 8. graph
    g = client.get(f"/api/cases/{cid}/graph", headers=admin_headers).json()
    assert g["stats"]["node_count"] >= 2
    # 9. locations with impossible travel
    loc = client.get(f"/api/cases/{cid}/locations", headers=admin_headers).json()
    assert loc["total"] == 2 and len(loc["impossible_travel_flags"]) == 1
    # 10. anomalies
    det = client.post(f"/api/cases/{cid}/anomalies/detect", headers=admin_headers).json()
    assert det["created"] >= 1
    an = client.get(f"/api/cases/{cid}/anomalies", headers=admin_headers).json()
    client.put(f"/api/cases/{cid}/anomalies/{an[0]['id']}/review?status=confirmed", headers=admin_headers)
    # 11. note annotation
    client.post(f"/api/cases/{cid}/notes?content=Reviewed+the+transfer+records", headers=admin_headers)
    # 12. report json + pdf
    jr = client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "json"}, headers=admin_headers)
    assert jr.status_code == 200
    jd = client.get(f"/api/cases/{cid}/reports/{jr.json()['id']}/download", headers=admin_headers).json() if False else None
    pdf = client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "pdf"}, headers=admin_headers)
    assert pdf.status_code == 200
    pdf_dl = client.get(f"/api/cases/{cid}/reports/{pdf.json()['id']}/download", headers=admin_headers)
    assert pdf_dl.content.startswith(b"%PDF-")
    # 13. audit chain valid
    assert client.get("/api/audit/verify", headers=admin_headers).json()["valid"] is True
    # 14. dashboard stats reflect this data
    stats = client.get("/api/dashboard/stats", headers=admin_headers).json()
    assert stats["case_count"] >= 1 and stats["record_count"] >= 5 and stats["confirmed_anomalies"] >= 1

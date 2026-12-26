import os
import tempfile
from pathlib import Path

# configure before importing app
os.environ["UFDR_DATA_DIR"] = tempfile.mkdtemp()
os.environ["UFDR_UPLOAD_DIR"] = tempfile.mkdtemp()
os.environ["UFDR_VECTOR_DIR"] = tempfile.mkdtemp()
os.environ["UFDR_ADMIN_PASSWORD"] = "TestPass123!"
os.environ["UFDR_ALLOW_SELF_REGISTRATION"] = "true"

from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal, init_db
from app.services.bootstrap import ensure_first_admin
init_db()
ensure_first_admin()
from app.services.synthetic_data import generate_case

client = TestClient(app)


def _login(email="admin@ufdr.local", password="TestPass123!"):
    r = client.post("/api/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_auth_me():
    token = _login()
    r = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["role"] == "admin"


def test_case_isolation():
    token = _login()
    h = {"Authorization": f"Bearer {token}"}
    # create case as admin
    r = client.post("/api/cases", json={"title": "T", "description": "d"}, headers=h)
    assert r.status_code == 200
    cid = r.json()["case_id"]
    # create a second user (investigator) via self-reg
    r2 = client.post("/api/auth/register", json={"email": "inv@test.com", "password": "password123", "full_name": "Inv"})
    assert r2.status_code == 200
    tok2 = r2.json()["access_token"]
    h2 = {"Authorization": f"Bearer {tok2}"}
    # second user should not see first user's case
    r3 = client.get(f"/api/cases/{cid}", headers=h2)
    assert r3.status_code == 403


def test_demo_end_to_end():
    token = _login()
    h = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/demo/generate", json={"size": "small", "seed": 7}, headers=h)
    assert r.status_code == 200
    cid = r.json()["case_id"]
    # search
    r = client.get(f"/api/cases/{cid}/search?q=transfer", headers=h)
    assert r.status_code == 200
    assert r.json()["total"] >= 0
    # entities
    r = client.get(f"/api/cases/{cid}/entities", headers=h)
    assert r.status_code == 200
    assert len(r.json()) > 0
    # anomalies detect
    r = client.post(f"/api/cases/{cid}/anomalies/detect", headers=h)
    assert r.status_code == 200
    # timeline
    r = client.get(f"/api/cases/{cid}/timeline", headers=h)
    assert r.status_code == 200
    assert r.json()["total"] > 0
    # graph
    r = client.get(f"/api/cases/{cid}/graph", headers=h)
    assert r.status_code == 200
    assert "stats" in r.json()
    # locations
    r = client.get(f"/api/cases/{cid}/locations", headers=h)
    assert r.status_code == 200
    # assistant
    r = client.post(f"/api/cases/{cid}/assistant/ask", json={"question": "financial transfer"}, headers=h)
    assert r.status_code == 200
    assert "citations" in r.json()
    # report
    r = client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "report_type": "investigation", "format": "pdf"}, headers=h)
    assert r.status_code == 200
    rid = r.json()["id"]
    r = client.get(f"/api/cases/{cid}/reports/{rid}/download", headers=h)
    assert r.status_code == 200
    assert len(r.content) > 0
    # audit verify
    r = client.get("/api/audit/verify", headers=h)
    assert r.status_code == 200
    assert r.json()["valid"] is True


def test_upload_and_hash_verify():
    token = _login()
    h = {"Authorization": f"Bearer {token}"}
    # create case
    r = client.post("/api/cases", json={"title": "UploadTest"}, headers=h)
    cid = r.json()["case_id"]
    # upload csv
    csv_content = "sender,recipient,content,timestamp,source\nAlice,Bob,Hello world,2024-01-01 10:00:00,SMS\n"
    files = {"file": ("test.csv", csv_content, "text/csv")}
    r = client.post(f"/api/cases/{cid}/evidence/upload", files=files, headers=h)
    assert r.status_code == 200, r.text
    eid = r.json()["evidence_id"]
    assert r.json()["record_count"] == 1
    # verify integrity
    r = client.get(f"/api/cases/{cid}/evidence/{eid}/verify", headers=h)
    assert r.status_code == 200
    assert r.json()["intact"] is True
    # zip bomb protection
    import zipfile, io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("big.txt", "A" * (1024*1024))
    # not a bomb; just ensure upload works
    files = {"file": ("a.zip", buf.getvalue(), "application/zip")}
    r = client.post(f"/api/cases/{cid}/evidence/upload", files=files, headers=h)
    assert r.status_code == 200


def test_cross_case_leakage():
    token = _login()
    h = {"Authorization": f"Bearer {token}"}
    r1 = client.post("/api/cases", json={"title": "C1"}, headers=h)
    r2 = client.post("/api/cases", json={"title": "C2"}, headers=h)
    cid1 = r1.json()["case_id"]
    cid2 = r2.json()["case_id"]
    # upload to cid1
    csv_content = "sender,recipient,content,timestamp\nX,Y,secret,2024-01-01 10:00:00\n"
    files = {"file": ("s.csv", csv_content, "text/csv")}
    client.post(f"/api/cases/{cid1}/evidence/upload", files=files, headers=h)
    # search in cid2 should not find "secret"
    r = client.get(f"/api/cases/{cid2}/search?q=secret", headers=h)
    assert r.status_code == 200
    assert r.json()["total"] == 0

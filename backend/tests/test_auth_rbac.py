"""Authentication, token validation, RBAC, and authorization isolation tests."""
from __future__ import annotations

import time
import uuid

from jose import jwt

from conftest import login, upload, ADMIN_EMAIL, ADMIN_PASSWORD, USER_PASSWORD, SAMPLE_CSV
from app.config import get_settings
from app.security import create_access_token


def test_invalid_login_returns_401(client):
    r = client.post("/api/auth/login", data={"username": ADMIN_EMAIL, "password": "WrongPassword!1"})
    assert r.status_code == 401


def test_missing_token_returns_401(client):
    assert client.get("/api/cases").status_code == 401
    assert client.get("/api/users/me").status_code == 401


def test_modified_token_is_rejected(client, admin_headers):
    token = admin_headers["Authorization"].split(" ", 1)[1]
    bad = token[:-3] + ("aaa" if not token.endswith("aaa") else "bbb")
    r = client.get("/api/users/me", headers={"Authorization": f"Bearer {bad}"})
    assert r.status_code == 401


def test_expired_token_is_rejected(client):
    s = get_settings()
    now = int(time.time())
    payload = {"sub": "1", "role": "admin", "iss": s.jwt_issuer, "aud": s.jwt_audience,
               "iat": now - 7200, "exp": now - 3600}
    token = jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)
    r = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_wrong_issuer_token_is_rejected(client):
    s = get_settings()
    now = int(time.time())
    payload = {"sub": "1", "role": "admin", "iss": "attacker", "aud": s.jwt_audience,
               "iat": now, "exp": now + 3600}
    token = jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)
    assert client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_with_foreign_secret_is_rejected(client, admin_headers):
    s = get_settings()
    now = int(time.time())
    payload = {"sub": "1", "role": "admin", "iss": s.jwt_issuer, "aud": s.jwt_audience,
               "iat": now, "exp": now + 3600}
    forged = jwt.encode(payload, "some-other-secret-key-000000000000000000", algorithm=s.jwt_algorithm)
    assert client.get("/api/users/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_token_subject_not_existing_is_rejected(client):
    token = create_access_token("999999", "admin")
    assert client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_weak_password_registration_is_rejected(client):
    email = f"weak-{uuid.uuid4().hex[:6]}@test.local"
    r = client.post("/api/auth/register", json={"email": email, "password": "password123"})
    assert r.status_code == 400


def test_invalid_email_registration_is_rejected(client):
    r = client.post("/api/auth/register", json={"email": "not-an-email", "password": USER_PASSWORD})
    assert r.status_code == 400


def test_self_registration_can_be_disabled(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "allow_self_registration", False)
    r = client.post("/api/auth/register", json={"email": f"x-{uuid.uuid4().hex[:6]}@test.local", "password": USER_PASSWORD})
    assert r.status_code == 403


def test_self_registration_cannot_request_admin(client):
    email = f"esc-{uuid.uuid4().hex[:6]}@test.local"
    r = client.post("/api/auth/register", json={"email": email, "password": USER_PASSWORD, "role": "admin"})
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "investigator"


def test_admin_only_user_list(client, admin_headers, make_user):
    inv = make_user("investigator")
    assert client.get("/api/users", headers=inv["headers"]).status_code == 403
    assert client.post("/api/users", json={"email": f"a-{uuid.uuid4().hex[:6]}@test.local", "password": USER_PASSWORD},
                       headers=inv["headers"]).status_code == 403
    assert client.get("/api/users", headers=admin_headers).status_code == 200


def test_admin_only_system_status(client, make_user, admin_headers):
    inv = make_user("investigator")
    assert client.get("/api/system/status", headers=inv["headers"]).status_code == 403
    r = client.get("/api/system/status", headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert "encryption_at_rest" in body and "audit_chain" in body
    assert "jwt_secret" not in str(body).lower()


def test_visitor_is_read_only(client, make_user, new_case):
    visitor = make_user("visitor")
    h = visitor["headers"]
    assert client.post("/api/cases", json={"title": "v"}, headers=h).status_code == 403
    cid = new_case("Visitor test case")
    assert client.post(f"/api/cases/{cid}/evidence/upload", files={"file": ("a.csv", SAMPLE_CSV, "text/csv")}, headers=h).status_code == 403
    assert client.post(f"/api/cases/{cid}/notes?content=hi", headers=h).status_code == 403
    assert client.post(f"/api/cases/{cid}/anomalies/detect", headers=h).status_code == 403
    assert client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "pdf"}, headers=h).status_code == 403
    assert client.post("/api/demo/generate", json={"size": "small", "seed": 1}, headers=h).status_code == 403


def test_case_access_isolation_all_endpoints(client, admin_headers, make_user, new_case):
    owner = make_user("investigator")
    other = make_user("investigator")
    cid = new_case("Owner case", owner["headers"])
    r = upload(client, owner["headers"], cid, "e.csv", SAMPLE_CSV, "text/csv")
    assert r.status_code == 200
    eid = r.json()["evidence_id"]
    h = other["headers"]
    assert client.get(f"/api/cases/{cid}", headers=h).status_code == 403
    assert client.post(f"/api/cases/{cid}/evidence/upload", files={"file": ("a.csv", SAMPLE_CSV, "text/csv")}, headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/evidence", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/evidence/{eid}/verify", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/evidence/{eid}/download", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/records", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/search", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/timeline", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/graph", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/entities", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/anomalies", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/locations", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/reports", headers=h).status_code == 403
    assert client.get(f"/api/cases/{cid}/audit", headers=h).status_code == 403
    assert client.post(f"/api/cases/{cid}/assistant/ask", json={"question": "transfer"}, headers=h).status_code == 403
    assert client.put(f"/api/cases/{cid}", json={"title": "hacked"}, headers=h).status_code == 403
    assert client.delete(f"/api/cases/{cid}", headers=h).status_code == 403
    # List only shows own cases
    listed = [c["case_id"] for c in client.get("/api/cases", headers=h).json()]
    assert cid not in listed


def test_legacy_query_cannot_read_other_case(client, make_user, new_case):
    owner = make_user("investigator")
    other = make_user("investigator")
    cid = new_case("Legacy owner", owner["headers"])
    upload(client, owner["headers"], cid, "secret.csv",
           "sender,recipient,content,timestamp\nA,B,topsecretpayload,2024-01-01 10:00:00\n", "text/csv")
    # Critical regression: legacy /query must not resolve a case the caller does not own.
    r = client.post("/query", json={"case_id": cid, "query": "topsecretpayload"}, headers=other["headers"])
    assert r.status_code == 403
    r = client.post("/query", json={"query": "topsecretpayload"}, headers=other["headers"])
    assert r.status_code == 400
    # Legacy endpoints also block access.
    assert client.get(f"/analyze/entities/{cid}", headers=other["headers"]).status_code == 403
    assert client.get(f"/relationships/{cid}", headers=other["headers"]).status_code == 403
    assert client.get(f"/query/history/{cid}", headers=other["headers"]).status_code == 403
    assert client.post("/generate-report", json={"case_id": cid, "format": "json"}, headers=other["headers"]).status_code == 403
    # Owner can use legacy query.
    r = client.post("/query", json={"case_id": cid, "query": "topsecretpayload"}, headers=owner["headers"])
    assert r.status_code == 200 and r.json()["total"] == 1


def test_cross_case_search_and_report_isolation(client, make_user, new_case):
    owner = make_user("investigator")
    other = make_user("investigator")
    cid1 = new_case("C1", owner["headers"])
    upload(client, owner["headers"], cid1, "s.csv",
           "sender,recipient,content,timestamp\nX,Y,uniquesecretword,2024-01-01 10:00:00\n", "text/csv")
    rep = client.post(f"/api/cases/{cid1}/reports", json={"case_id": cid1, "format": "json"}, headers=owner["headers"])
    assert rep.status_code == 200
    rid = rep.json()["id"]

    # Second user's own case must not find C1 data.
    cid2 = new_case("C2", other["headers"])
    assert client.get(f"/api/cases/{cid2}/search?q=uniquesecretword", headers=other["headers"]).json()["total"] == 0
    assert client.get(f"/api/cases/{cid2}/records", headers=other["headers"]).json()["total"] == 0
    # Direct report download under own case URL cannot fetch C1's report.
    assert client.get(f"/api/cases/{cid2}/reports/{rid}/download", headers=other["headers"]).status_code == 404
    assert client.get(f"/api/cases/{cid1}/reports/{rid}/download", headers=other["headers"]).status_code == 403


def test_report_and_evidence_download_require_case_ownership(client, make_user, new_case):
    owner = make_user("investigator")
    other = make_user("investigator")
    cid = new_case("Download auth", owner["headers"])
    eid = upload(client, owner["headers"], cid, "d.csv", SAMPLE_CSV, "text/csv").json()["evidence_id"]
    rep = client.post(f"/api/cases/{cid}/reports", json={"case_id": cid, "format": "csv"}, headers=owner["headers"]).json()
    assert client.get(f"/api/cases/{cid}/evidence/{eid}/download", headers=other["headers"]).status_code == 403
    assert client.get(f"/api/cases/{cid}/reports/{rep['id']}/download", headers=other["headers"]).status_code == 403
    r = client.get(f"/api/cases/{cid}/evidence/{eid}/download", headers=owner["headers"])
    assert r.status_code == 200 and len(r.content) > 0


def test_role_change_takes_effect_immediately(client, admin_headers, make_user):
    inv = make_user("investigator")
    r = client.put(f"/api/users/{inv['id']}", json={"role": "analyst"}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["role"] == "analyst"
    # Same old token now resolves as analyst, so admin URL is still forbidden.
    assert client.get("/api/users", headers=inv["headers"]).status_code == 403
    assert client.get("/api/users/me", headers=inv["headers"]).json()["role"] == "analyst"


def test_last_admin_cannot_be_disabled_or_demoted(client, admin_headers):
    me = client.get("/api/users/me", headers=admin_headers).json()
    r = client.put(f"/api/users/{me['id']}", json={"is_active": False}, headers=admin_headers)
    assert r.status_code == 400
    r = client.put(f"/api/users/{me['id']}", json={"role": "analyst"}, headers=admin_headers)
    assert r.status_code == 400


def test_disabled_user_cannot_login(client, admin_headers, make_user):
    u = make_user("analyst")
    assert client.put(f"/api/users/{u['id']}", json={"is_active": False}, headers=admin_headers).status_code == 200
    r = client.post("/api/auth/login", data={"username": u["email"], "password": u["password"]})
    assert r.status_code in (401, 403)
    # Existing token also stops working.
    assert client.get("/api/users/me", headers=u["headers"]).status_code == 401


def test_password_change_flow(client, make_user):
    u = make_user("analyst")
    r = client.post("/api/auth/change-password", json={"current_password": u["password"], "new_password": "NewStrongPass456!"},
                    headers=u["headers"])
    assert r.status_code == 200
    assert client.post("/api/auth/login", data={"username": u["email"], "password": u["password"]}).status_code == 401
    login(client, u["email"], "NewStrongPass456!")


def test_login_throttle_after_repeated_failures(client):
    email = f"throttle-{uuid.uuid4().hex[:8]}@test.local"
    for _ in range(8):
        client.post("/api/auth/login", data={"username": email, "password": "WrongPass123!"})
    r = client.post("/api/auth/login", data={"username": email, "password": "WrongPass123!"})
    assert r.status_code == 429


def test_security_headers_present(client):
    r = client.get("/api/health")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" in r.headers
    assert r.headers.get("Referrer-Policy") == "no-referrer"
    assert "Cache-Control" in r.headers


def test_auth_config_is_public_and_non_sensitive(client):
    r = client.get("/api/auth/config")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"allow_self_registration", "demo_mode", "environment"}
    assert "password" not in str(body).lower() and "secret" not in str(body).lower()

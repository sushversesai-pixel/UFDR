"""Shared test configuration.

Environment is configured before importing the application so every test module
uses an isolated temporary data directory and a deterministic test admin.
"""
from __future__ import annotations

import os
import tempfile
import uuid

os.environ["UFDR_DATA_DIR"] = tempfile.mkdtemp(prefix="ufdr_data_")
os.environ["UFDR_UPLOAD_DIR"] = tempfile.mkdtemp(prefix="ufdr_up_")
os.environ["UFDR_VECTOR_DIR"] = tempfile.mkdtemp(prefix="ufdr_vec_")
os.environ["UFDR_ENV"] = "local"
os.environ["UFDR_JWT_SECRET"] = "test-secret-value-that-is-long-enough-for-tests-123456"
os.environ["UFDR_ADMIN_EMAIL"] = "admin@ufdr.local"
os.environ["UFDR_ADMIN_PASSWORD"] = "TestAdmin!2026"
os.environ["UFDR_ALLOW_SELF_REGISTRATION"] = "true"
os.environ["UFDR_LIGHTWEIGHT_MODE"] = "true"
os.environ["UFDR_RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["UFDR_LOGIN_RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["UFDR_OLLAMA_URL"] = ""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.config import get_settings

ADMIN_EMAIL = "admin@ufdr.local"
ADMIN_PASSWORD = "TestAdmin!2026"
USER_PASSWORD = "StrongPass123!"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def login(client, email, password):
    r = client.post("/api/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin_headers(client):
    return login(client, ADMIN_EMAIL, ADMIN_PASSWORD)


@pytest.fixture()
def settings():
    return get_settings()


@pytest.fixture()
def make_user(client, admin_headers):
    """Factory creating a user with a unique email and returning headers + user info."""
    created = []

    def _make(role="investigator"):
        email = f"{role}-{uuid.uuid4().hex[:8]}@test.local"
        if role in ("investigator", "analyst"):
            r = client.post("/api/auth/register", json={
                "email": email, "password": USER_PASSWORD, "full_name": role.title(), "role": role,
            })
            assert r.status_code == 200, r.text
            user_id = r.json()["user"]["id"]
        else:
            r = client.post("/api/users", json={
                "email": email, "password": USER_PASSWORD, "full_name": role.title(), "role": role,
            }, headers=admin_headers)
            assert r.status_code == 200, r.text
            user_id = r.json()["id"]
        headers = login(client, email, USER_PASSWORD)
        data = {"email": email, "password": USER_PASSWORD, "headers": headers, "id": user_id, "role": role}
        created.append(data)
        return data

    return _make


@pytest.fixture()
def new_case(client, admin_headers):
    def _new(title="Test Case", headers=None):
        h = headers or admin_headers
        r = client.post("/api/cases", json={"title": title}, headers=h)
        assert r.status_code == 200, r.text
        return r.json()["case_id"]
    return _new


def upload(client, headers, case_id, filename, content, content_type="application/octet-stream"):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return client.post(
        f"/api/cases/{case_id}/evidence/upload",
        files={"file": (filename, content, content_type)},
        headers=headers,
    )


SAMPLE_CSV = (
    "sender,recipient,content,timestamp,source\n"
    "Alice,+15550101,Please transfer $5000 to account 123,2024-01-02T10:00:00Z,SMS\n"
    "Bob,Alice,Call me tonight,2024-01-02 23:30:00,SMS\n"
    "alice@example.com,bob@example.com,Invoice attached at http://example.com/inv,2024-01-03T01:15:00Z,Email\n"
)

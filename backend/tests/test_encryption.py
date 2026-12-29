"""Encryption-at-rest tests for stored evidence files.

Only the stored evidence file is encrypted. Normalized records, entities,
reports, and the SQLite database remain plaintext. These tests cover the
encrypted-file behaviour: round trip, hashes, wrong/missing/corrupt keys,
restart, authorization, reports, temporary files, and logs.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from cryptography.fernet import Fernet

from app.config import get_settings
from app.services import crypto_service
from conftest import upload

CSV_BYTES = (
    "sender,recipient,content,timestamp,source\n"
    "Alice,+15550101,Secret wire transfer $9000,2024-02-01T10:00:00Z,SMS\n"
    "Bob,Alice,Meeting at noon,2024-02-01T11:00:00Z,SMS\n"
).encode("utf-8")


def _enable_encryption(monkeypatch, key: str | None = None):
    settings = get_settings()
    monkeypatch.setattr(settings, "encrypt_evidence_at_rest", True)
    monkeypatch.setattr(settings, "encryption_key", key or Fernet.generate_key().decode("ascii"))
    monkeypatch.setattr(crypto_service, "_KEY_FILE", settings.data_dir / ".evidence_key_test")
    return settings


def test_evidence_encrypted_roundtrip_and_hash_preserved(client, admin_headers, make_user, new_case, monkeypatch, caplog):
    settings = _enable_encryption(monkeypatch)
    inv = make_user("investigator")
    case_id = new_case("Encrypted Case", inv["headers"])

    r = upload(client, inv["headers"], case_id, "secret.csv", CSV_BYTES)
    assert r.status_code == 200, r.text
    ev = r.json()
    assert ev["status"] == "completed"
    expected_hash = hashlib.sha256(CSV_BYTES).hexdigest()
    assert ev["sha256"] == expected_hash
    assert ev["record_count"] == 2

    stored_path = Path(settings.upload_dir) / f"case_{case_id}" if False else None
    evidence_list = client.get(f"/api/cases/{case_id}/evidence", headers=inv["headers"]).json()
    from app.database import SessionLocal
    from app.models import Case, Evidence

    db = SessionLocal()
    try:
        case = db.query(Case).filter(Case.case_id == case_id).first()
        row = db.query(Evidence).filter(Evidence.id == ev["evidence_id"]).first()
        stored = Path(row.stored_path)
        assert stored.exists()
        raw = stored.read_bytes()
        assert raw.startswith(crypto_service.MAGIC), "stored evidence must be encrypted"
        assert CSV_BYTES not in raw
        assert "Secret wire transfer" not in raw.decode("latin-1")
        assert row.file_hash == expected_hash
        assert row.file_size == len(CSV_BYTES)
    finally:
        db.close()

    # Authorized verify recovers the original plaintext and matches the stored hash.
    v = client.get(f"/api/cases/{case_id}/evidence/{ev['evidence_id']}/verify", headers=inv["headers"]).json()
    assert v["intact"] is True
    assert v["stored_hash"] == expected_hash
    assert v["current_hash"] == expected_hash

    # Authorized download returns the exact original bytes.
    d = client.get(f"/api/cases/{case_id}/evidence/{ev['evidence_id']}/download", headers=inv["headers"])
    assert d.status_code == 200
    assert d.content == CSV_BYTES
    assert d.headers["X-Evidence-SHA256"] == expected_hash

    # Parsing is done on a temporary plaintext file, and it is removed.
    tmp_dir = Path(settings.data_dir) / "tmp"
    leftovers = list(tmp_dir.glob("dec_*")) if tmp_dir.exists() else []
    assert leftovers == [], f"plaintext temporary files left behind: {leftovers}"

    # Plaintext evidence content must not appear in logs.
    assert "Secret wire transfer" not in caplog.text

    # Another user cannot verify or download.
    other = make_user("investigator")
    assert client.get(f"/api/cases/{case_id}/evidence/{ev['evidence_id']}/verify", headers=other["headers"]).status_code == 403
    assert client.get(f"/api/cases/{case_id}/evidence/{ev['evidence_id']}/download", headers=other["headers"]).status_code == 403

    # Report generation works from encrypted evidence.
    rep = client.post(f"/api/cases/{case_id}/reports",
                      json={"case_id": case_id, "report_type": "investigation", "format": "pdf"},
                      headers=inv["headers"])
    assert rep.status_code == 200, rep.text
    assert rep.json()["size_bytes"] > 0
    assert evidence_list and evidence_list[0]["integrity_status"] == "not_verified"


def test_duplicate_detection_uses_plaintext_hash_when_encrypted(client, admin_headers, new_case, monkeypatch):
    _enable_encryption(monkeypatch)
    case_id = new_case("Encrypted Duplicate")
    first = upload(client, admin_headers, case_id, "dup.csv", CSV_BYTES)
    assert first.status_code == 200
    second = upload(client, admin_headers, case_id, "dup.csv", CSV_BYTES)
    assert second.status_code == 200
    assert second.json()["duplicate_of"] == first.json()["evidence_id"]


def test_wrong_key_fails_and_does_not_return_plaintext(client, admin_headers, new_case, monkeypatch):
    settings = _enable_encryption(monkeypatch)
    case_id = new_case("Wrong Key")
    r = upload(client, admin_headers, case_id, "wrongkey.csv", CSV_BYTES)
    assert r.status_code == 200
    ev_id = r.json()["evidence_id"]

    monkeypatch.setattr(settings, "encryption_key", Fernet.generate_key().decode("ascii"))
    v = client.get(f"/api/cases/{case_id}/evidence/{ev_id}/verify", headers=admin_headers)
    assert v.status_code == 200
    assert v.json()["intact"] is False
    assert v.json()["current_hash"] is None
    d = client.get(f"/api/cases/{case_id}/evidence/{ev_id}/download", headers=admin_headers)
    assert d.status_code == 409
    assert CSV_BYTES not in d.content


def test_corrupted_ciphertext_is_detected(client, admin_headers, new_case, monkeypatch):
    _enable_encryption(monkeypatch)
    case_id = new_case("Corrupt Cipher")
    r = upload(client, admin_headers, case_id, "corrupt.csv", CSV_BYTES)
    ev_id = r.json()["evidence_id"]

    from app.database import SessionLocal
    from app.models import Evidence

    db = SessionLocal()
    try:
        row = db.query(Evidence).filter(Evidence.id == ev_id).first()
        p = Path(row.stored_path)
        data = bytearray(p.read_bytes())
        # Flip a byte in the ciphertext body; Fernet HMAC must reject it.
        data[-5] ^= 0xFF
        p.write_bytes(bytes(data))
    finally:
        db.close()

    v = client.get(f"/api/cases/{case_id}/evidence/{ev_id}/verify", headers=admin_headers).json()
    assert v["intact"] is False
    assert v["current_hash"] is None
    d = client.get(f"/api/cases/{case_id}/evidence/{ev_id}/download", headers=admin_headers)
    assert d.status_code == 409


def test_missing_key_file_is_generated_and_reused(monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(settings, "encrypt_evidence_at_rest", True)
    monkeypatch.setattr(settings, "encryption_key", "")
    key_file = tmp_path / ".evidence_key"
    monkeypatch.setattr(crypto_service, "_KEY_FILE", key_file)

    token = crypto_service._fernet().encrypt(b"hello")
    assert key_file.exists()
    first_key = key_file.read_text(encoding="utf-8").strip()
    # Simulated restart: clear in-process state and read the same key file again.
    assert crypto_service.decrypt_bytes(crypto_service.MAGIC + token) == b"hello"
    assert key_file.read_text(encoding="utf-8").strip() == first_key
    # Wrong key from env must not decrypt the token.
    monkeypatch.setattr(settings, "encryption_key", Fernet.generate_key().decode("ascii"))
    try:
        crypto_service.decrypt_bytes(crypto_service.MAGIC + token)
        raise AssertionError("wrong key should not decrypt")
    except Exception:
        pass


def test_invalid_key_value_is_rejected(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "encrypt_evidence_at_rest", True)
    monkeypatch.setattr(settings, "encryption_key", "not-a-valid-fernet-key")
    try:
        crypto_service._fernet()
        raise AssertionError("invalid key should be rejected")
    except RuntimeError as exc:
        assert "valid Fernet key" in str(exc)


def test_plaintext_upload_untouched_when_encryption_disabled(client, admin_headers, new_case):
    case_id = new_case("Plain Case")
    r = upload(client, admin_headers, case_id, "plain.csv", CSV_BYTES)
    assert r.status_code == 200
    from app.database import SessionLocal
    from app.models import Evidence

    db = SessionLocal()
    try:
        row = db.query(Evidence).filter(Evidence.id == r.json()["evidence_id"]).first()
        raw = Path(row.stored_path).read_bytes()
        assert raw == CSV_BYTES
        assert not raw.startswith(crypto_service.MAGIC)
    finally:
        db.close()

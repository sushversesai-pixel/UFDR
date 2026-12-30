"""Optional evidence encryption at rest using Fernet (AES-128-CBC + HMAC).

This is an optional, established-library encryption layer, enabled with
UFDR_ENCRYPT_EVIDENCE_AT_REST=true. The original evidence SHA-256 is always
computed over the plaintext before encryption, so integrity verification is
independent of the encryption layer.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path

from ..config import get_settings

settings = get_settings()

MAGIC = b"UFDRENC1\x00"
_KEY_FILE = settings.data_dir / ".evidence_key"


def _fernet():
    try:
        from cryptography.fernet import Fernet
    except Exception as exc:  # pragma: no cover - dependency is expected
        raise RuntimeError("cryptography is required for encryption at rest") from exc

    key = settings.encryption_key.strip()
    if not key:
        key_path = _KEY_FILE
        key_path.parent.mkdir(parents=True, exist_ok=True)
        if key_path.exists():
            key = key_path.read_text(encoding="utf-8").strip()
        if not key:
            key = Fernet.generate_key().decode("ascii")
            key_path.write_text(key, encoding="utf-8")
            try:
                os.chmod(key_path, stat.S_IRUSR | stat.S_IWUSR)
            except OSError:
                pass
    try:
        return Fernet(key.encode("ascii"))
    except Exception as exc:
        raise RuntimeError("UFDR_ENCRYPTION_KEY is not a valid Fernet key") from exc


def is_encrypted_file(path: Path | str) -> bool:
    try:
        with open(path, "rb") as fh:
            return fh.read(len(MAGIC)) == MAGIC
    except OSError:
        return False


def encrypt_file_in_place(path: Path) -> None:
    """Replace a plaintext evidence file with its encrypted form."""
    if not settings.encrypt_evidence_at_rest or is_encrypted_file(path):
        return
    token = _fernet().encrypt(path.read_bytes())
    path.write_bytes(MAGIC + token)


def decrypt_bytes(data: bytes) -> bytes:
    if not data.startswith(MAGIC):
        return data
    return _fernet().decrypt(data[len(MAGIC):])


def read_plaintext(path: Path | str) -> bytes:
    data = Path(path).read_bytes()
    return decrypt_bytes(data)


def decrypt_to_temp(path: Path | str, temp_dir: Path) -> Path:
    """Return a plaintext path for parsing. Caller must delete it."""
    if not is_encrypted_file(path):
        return Path(path)
    temp_dir.mkdir(parents=True, exist_ok=True)
    import secrets
    out = temp_dir / f"dec_{secrets.token_hex(8)}{Path(path).suffix}"
    out.write_bytes(decrypt_bytes(Path(path).read_bytes()))
    try:
        out.chmod(0o600)
    except OSError:
        pass
    return out

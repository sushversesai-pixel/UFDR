"""Application configuration loaded from environment variables.

Local defaults let the app run on a fresh Windows machine. Non-local
environments must provide secrets explicitly; the app refuses to start
with generated/development secrets when UFDR_ENV is production or public.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


class Settings(BaseModel):
    app_name: str = "UFDR Sentinel"
    app_version: str = "2.0.0"
    environment: str = os.getenv("UFDR_ENV", "local").strip().lower()

    # Storage
    data_dir: Path = Path(os.getenv("UFDR_DATA_DIR", str(BASE_DIR / "data")))
    upload_dir: Path = Path(os.getenv("UFDR_UPLOAD_DIR", str(BASE_DIR / "uploads")))
    vector_dir: Path = Path(os.getenv("UFDR_VECTOR_DIR", str(BASE_DIR / "vector_index")))
    database_url: str = os.getenv("UFDR_DATABASE_URL", "")
    frontend_dir: str = os.getenv("UFDR_FRONTEND_DIR", str(BASE_DIR.parent / "dist"))

    # Security
    jwt_secret: str = os.getenv("UFDR_JWT_SECRET", "")
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "ufdr-sentinel"
    jwt_audience: str = "ufdr-sentinel-api"
    access_token_minutes: int = _env_int("UFDR_ACCESS_TOKEN_MINUTES", 60)
    allow_self_registration: bool = _env_bool("UFDR_ALLOW_SELF_REGISTRATION", False)
    encrypt_evidence_at_rest: bool = _env_bool("UFDR_ENCRYPT_EVIDENCE_AT_REST", False)
    encryption_key: str = os.getenv("UFDR_ENCRYPTION_KEY", "")
    admin_email: str = os.getenv("UFDR_ADMIN_EMAIL", "").strip()
    admin_password: str = os.getenv("UFDR_ADMIN_PASSWORD", "")
    admin_name: str = os.getenv("UFDR_ADMIN_NAME", "Administrator").strip() or "Administrator"

    # Ingestion limits
    max_upload_bytes: int = _env_int("UFDR_MAX_UPLOAD_BYTES", 100 * 1024 * 1024)
    max_extracted_bytes: int = _env_int("UFDR_MAX_EXTRACTED_BYTES", 300 * 1024 * 1024)
    max_archive_entries: int = _env_int("UFDR_MAX_ARCHIVE_ENTRIES", 5000)
    max_compression_ratio: int = _env_int("UFDR_MAX_COMPRESSION_RATIO", 100)
    parser_timeout_seconds: int = _env_int("UFDR_PARSER_TIMEOUT_SECONDS", 120)
    max_records_per_file: int = _env_int("UFDR_MAX_RECORDS_PER_FILE", 200000)
    max_zip_depth: int = _env_int("UFDR_MAX_ZIP_DEPTH", 2)

    # AI / retrieval
    lightweight_mode: bool = _env_bool("UFDR_LIGHTWEIGHT_MODE", False)
    embedding_model: str = os.getenv("UFDR_EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    embedding_batch_size: int = _env_int("UFDR_EMBEDDING_BATCH_SIZE", 32)
    enable_spacy: bool = _env_bool("UFDR_ENABLE_SPACY", True)
    ollama_url: str = os.getenv("UFDR_OLLAMA_URL", "")
    ollama_model: str = os.getenv("UFDR_OLLAMA_MODEL", "")

    # Demo / public mode
    demo_mode: bool = _env_bool("UFDR_DEMO_MODE", False)
    visitor_email: str = os.getenv("UFDR_VISITOR_EMAIL", "visitor@demo.local")
    visitor_password: str = os.getenv("UFDR_VISITOR_PASSWORD", "")

    # CORS
    cors_origins: str = os.getenv("UFDR_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")

    # Rate limiting
    rate_limit_per_minute: int = _env_int("UFDR_RATE_LIMIT_PER_MINUTE", 240)
    login_rate_limit_per_minute: int = _env_int("UFDR_LOGIN_RATE_LIMIT_PER_MINUTE", 20)

    @property
    def is_public(self) -> bool:
        return self.environment in {"production", "public", "demo"}

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        db_path = (self.data_dir / "ufdr_sentinel.db").as_posix()
        return f"sqlite:///{db_path}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.upload_dir, self.vector_dir):
            d.mkdir(parents=True, exist_ok=True)

    def validate_runtime(self) -> None:
        """Fail closed on unsafe configuration in non-local environments."""
        if self.is_public:
            if not self.jwt_secret or len(self.jwt_secret) < 32:
                raise RuntimeError(
                    "UFDR_JWT_SECRET must be set to a random value of at least 32 characters "
                    "when UFDR_ENV is production/public/demo."
                )
            if any("localhost" in o or "127.0.0.1" in o for o in self.cors_origin_list) and self.environment == "production":
                raise RuntimeError("UFDR_CORS_ORIGINS must not contain localhost in production.")
        if self.encrypt_evidence_at_rest and not (self.encryption_key or (self.data_dir / ".evidence_key").exists()):
            # A key will be generated on first use; this is only informational.
            pass


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s

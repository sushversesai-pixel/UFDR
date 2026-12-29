"""SQLAlchemy ORM models for UFDR Sentinel."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False, default="")
    role = Column(String(32), nullable=False, default="investigator")  # admin, investigator, analyst
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    cases = relationship("Case", back_populates="owner", foreign_keys="Case.owner_id")


class Case(Base):
    __tablename__ = "cases"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    status = Column(String(32), nullable=False, default="open")  # open, in_progress, closed, archived
    priority = Column(String(16), nullable=False, default="medium")
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)
    archived = Column(Boolean, nullable=False, default=False)

    owner = relationship("User", back_populates="cases", foreign_keys=[owner_id])
    devices = relationship("Device", back_populates="case", cascade="all, delete-orphan")
    evidence = relationship("Evidence", back_populates="case", cascade="all, delete-orphan")
    records = relationship("EvidenceRecord", back_populates="case", cascade="all, delete-orphan")
    entities = relationship("Entity", back_populates="case", cascade="all, delete-orphan")
    anomalies = relationship("Anomaly", back_populates="case", cascade="all, delete-orphan")
    # Audit events are append-only custody records. They are not deleted with a case.
    audit_events = relationship("AuditEvent", back_populates="case")
    notes = relationship("CaseNote", back_populates="case", cascade="all, delete-orphan")
    bookmarks = relationship("Bookmark", back_populates="case", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="case", cascade="all, delete-orphan")


class Device(Base):
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    device_type = Column(String(64), nullable=False, default="unknown")
    metadata_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    case = relationship("Case", back_populates="devices")


class Evidence(Base):
    __tablename__ = "evidence"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=True)
    original_filename = Column(String(512), nullable=False)
    stored_path = Column(String(1024), nullable=False)
    file_hash = Column(String(64), nullable=False, index=True)
    file_size = Column(Integer, nullable=False, default=0)
    mime_type = Column(String(128), nullable=False, default="application/octet-stream")
    evidence_type = Column(String(64), nullable=False, default="unknown")
    source_format = Column(String(64), nullable=False, default="unknown")
    parser_version = Column(String(32), nullable=False, default="1.0")
    ingestion_timestamp = Column(DateTime(timezone=True), default=_now, nullable=False)
    processing_status = Column(String(32), nullable=False, default="processing")  # processing, completed, failed
    processing_error = Column(Text, nullable=True)
    record_count = Column(Integer, nullable=False, default=0)
    duplicate_of = Column(Integer, ForeignKey("evidence.id"), nullable=True)
    uploader_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    case = relationship("Case", back_populates="evidence")
    device = relationship("Device")
    records = relationship("EvidenceRecord", back_populates="evidence", cascade="all, delete-orphan")
    uploader = relationship("User")


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    evidence_id = Column(Integer, ForeignKey("evidence.id"), nullable=False, index=True)
    record_type = Column(String(64), nullable=False, index=True)  # message, call, contact, location, file, browser, event
    source = Column(String(128), nullable=False, default="unknown")
    sender = Column(String(255), nullable=True)
    recipient = Column(String(255), nullable=True)
    content = Column(Text, nullable=False, default="")
    normalized_content = Column(Text, nullable=False, default="")
    timestamp_original = Column(String(64), nullable=True)
    timestamp_utc = Column(DateTime(timezone=True), nullable=True, index=True)
    timezone = Column(String(64), nullable=True)
    location_json = Column(Text, nullable=False, default="{}")
    entities_json = Column(Text, nullable=False, default="[]")
    source_locator = Column(String(512), nullable=False, default="")
    metadata_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    case = relationship("Case", back_populates="records")
    evidence = relationship("Evidence", back_populates="records")


class Entity(Base):
    __tablename__ = "entities"
    __table_args__ = (UniqueConstraint("case_id", "entity_type", "normalized_value", name="uq_entity_case"),)

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    entity_type = Column(String(64), nullable=False, index=True)
    value = Column(String(512), nullable=False)
    normalized_value = Column(String(512), nullable=False, index=True)
    frequency = Column(Integer, nullable=False, default=0)
    first_seen = Column(DateTime(timezone=True), nullable=True)
    last_seen = Column(DateTime(timezone=True), nullable=True)
    metadata_json = Column(Text, nullable=False, default="{}")

    case = relationship("Case", back_populates="entities")
    links = relationship("EntityRecordLink", back_populates="entity", cascade="all, delete-orphan")


class EntityRecordLink(Base):
    __tablename__ = "entity_record_links"

    id = Column(Integer, primary_key=True, index=True)
    entity_id = Column(Integer, ForeignKey("entities.id"), nullable=False, index=True)
    record_id = Column(Integer, ForeignKey("evidence_records.id"), nullable=False, index=True)

    entity = relationship("Entity", back_populates="links")
    record = relationship("EvidenceRecord")


class Anomaly(Base):
    __tablename__ = "anomalies"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    anomaly_type = Column(String(64), nullable=False)
    evidence_ids_json = Column(Text, nullable=False, default="[]")
    record_ids_json = Column(Text, nullable=False, default="[]")
    observed_value = Column(String(255), nullable=False, default="")
    baseline = Column(String(255), nullable=False, default="")
    method = Column(String(64), nullable=False, default="")
    score = Column(Float, nullable=False, default=0.0)
    explanation = Column(Text, nullable=False, default="")
    limitations = Column(Text, nullable=False, default="")
    review_status = Column(String(32), nullable=False, default="pending")  # pending, reviewed, dismissed, confirmed
    reviewer_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    case = relationship("Case", back_populates="anomalies")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=True, index=True)
    event_type = Column(String(64), nullable=False, index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    target_type = Column(String(64), nullable=True)
    target_id = Column(String(64), nullable=True)
    timestamp = Column(DateTime(timezone=True), default=_now, nullable=False, index=True)
    details_json = Column(Text, nullable=False, default="{}")
    prev_hash = Column(String(64), nullable=False, default="")
    event_hash = Column(String(64), nullable=False, default="")

    case = relationship("Case", back_populates="audit_events")
    actor = relationship("User")


class CaseNote(Base):
    __tablename__ = "case_notes"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    case = relationship("Case", back_populates="notes")
    user = relationship("User")


class Bookmark(Base):
    __tablename__ = "bookmarks"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    record_id = Column(Integer, ForeignKey("evidence_records.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    note = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    case = relationship("Case", back_populates="bookmarks")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    report_type = Column(String(64), nullable=False)
    format = Column(String(16), nullable=False)
    filename = Column(String(512), nullable=False)
    stored_path = Column(String(1024), nullable=False)
    file_hash = Column(String(64), nullable=False, default="")
    size_bytes = Column(Integer, nullable=False, default=0)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    case = relationship("Case", back_populates="reports")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(128), primary_key=True)
    value = Column(Text, nullable=False, default="")
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

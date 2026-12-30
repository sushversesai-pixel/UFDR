"""Report generation: PDF, DOCX, JSON, CSV.

Reports contain traceable references to evidence files (SHA-256), record IDs,
source locators, original and normalized timestamps, and clearly separated
investigator annotations. They never claim legal admissibility.
"""
from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import datetime, timezone
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

from ..config import get_settings
from ..models import Case, Evidence, EvidenceRecord, Anomaly, AuditEvent, Entity, CaseNote
from .audit_service import verify_chain

settings = get_settings()

MAX_PDF_RECORDS = 60
MAX_CSV_RECORDS = 5000


def _fmt(dt) -> str:
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    return str(dt)[:19]


def _ts_status(r: EvidenceRecord) -> str:
    if r.timestamp_utc is None:
        return "unparsed"
    return "verified_timezone" if r.timezone else "assumed_utc"


def _collect(db, case: Case) -> dict[str, Any]:
    from .crypto_service import is_encrypted_file

    evidences = db.query(Evidence).filter(Evidence.case_id == case.id).order_by(Evidence.id).all()
    records = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case.id).order_by(
        EvidenceRecord.timestamp_utc.asc().nullslast(), EvidenceRecord.id.asc()).all()
    entities = db.query(Entity).filter(Entity.case_id == case.id).order_by(Entity.frequency.desc()).limit(30).all()
    anomalies = db.query(Anomaly).filter(Anomaly.case_id == case.id).order_by(Anomaly.id.desc()).all()
    notes = db.query(CaseNote).filter(CaseNote.case_id == case.id).order_by(CaseNote.id.asc()).all()
    audit_events = db.query(AuditEvent).filter(AuditEvent.case_id == case.id).order_by(AuditEvent.id.asc()).all()
    chain = verify_chain(db)

    evidence_rows = []
    for e in evidences:
        enc = False
        try:
            enc = is_encrypted_file(e.stored_path)
        except Exception:
            enc = False
        evidence_rows.append({
            "evidence_id": e.id,
            "filename": e.original_filename,
            "sha256": e.file_hash,
            "size_bytes": e.file_size,
            "source_format": e.source_format,
            "processing_status": e.processing_status,
            "record_count": e.record_count,
            "device_id": e.device_id,
            "uploader_id": e.uploader_id,
            "ingested_at": _fmt(e.ingestion_timestamp),
            "encrypted_at_rest": enc,
            "duplicate_of": e.duplicate_of,
        })

    record_rows = []
    for r in records:
        try:
            loc = json.loads(r.location_json or "{}")
        except Exception:
            loc = {}
        record_rows.append({
            "record_id": r.id,
            "evidence_id": r.evidence_id,
            "source_locator": r.source_locator,
            "record_type": r.record_type,
            "source": r.source,
            "sender": r.sender,
            "recipient": r.recipient,
            "timestamp_original": r.timestamp_original,
            "timestamp_utc": r.timestamp_utc.isoformat() if r.timestamp_utc else None,
            "timezone": r.timezone,
            "timestamp_status": _ts_status(r),
            "location": loc,
            "content": r.content,
            "normalized_content": r.normalized_content,
        })

    anomaly_rows = []
    for a in anomalies:
        anomaly_rows.append({
            "id": a.id,
            "anomaly_type": a.anomaly_type,
            "review_status": a.review_status,
            "score": a.score,
            "method": a.method,
            "observed_value": a.observed_value,
            "baseline": a.baseline,
            "explanation": a.explanation,
            "limitations": a.limitations,
            "record_ids": json.loads(a.record_ids_json or "[]"),
            "evidence_ids": json.loads(a.evidence_ids_json or "[]"),
        })

    entity_rows = [{
        "entity_type": e.entity_type,
        "value": e.value,
        "normalized_value": e.normalized_value,
        "frequency": e.frequency,
        "record_ids": [l.record_id for l in e.links],
    } for e in entities]

    return {
        "case": {
            "case_id": case.case_id,
            "title": case.title,
            "description": case.description,
            "status": case.status,
            "priority": case.priority,
            "created_at": _fmt(case.created_at),
            "updated_at": _fmt(case.updated_at),
        },
        "evidence": evidence_rows,
        "records": record_rows,
        "entities": entity_rows,
        "anomalies": anomaly_rows,
        "annotations": [{
            "note_id": n.id, "user_id": n.user_id, "content": n.content, "created_at": _fmt(n.created_at),
            "label": "Investigator annotation (not original evidence)",
        } for n in notes],
        "audit": {
            "case_event_count": len(audit_events),
            "global_chain_valid": chain["valid"],
            "global_event_count": chain["event_count"],
            "global_head_hash": chain["head_hash"],
            "broken_event_ids": chain["broken_event_ids"],
            "limitation": chain["limitations"],
        },
    }


def _build_pdf(data: dict, report_type: str, generated: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    h1, h2, h3, normal = styles["Heading1"], styles["Heading2"], styles["Heading3"], styles["Normal"]

    def P(text: str) -> Paragraph:
        return Paragraph(xml_escape(str(text)).replace("\n", "<br/>"), normal)

    c = data["case"]
    elems: list[Any] = []
    elems.append(Paragraph(f"UFDR Sentinel - {xml_escape(report_type.title())} Report", styles["Title"]))
    elems.append(Spacer(1, 8))
    elems.append(Paragraph(f"Case {xml_escape(c['case_id'])} — {xml_escape(c['title'])}", h2))
    elems.append(P(f"Generated: {generated}"))
    elems.append(P(f"Case status: {c['status']} | Priority: {c['priority']} | Created: {c['created_at']}"))
    if c["description"]:
        elems.append(P(f"Description: {c['description']}"))
    elems.append(P("Scope: This report is generated from authorized local evidence and automated analysis. "
                   "It is an investigative aid, not a certified forensic or legal document. Anomaly scores "
                   "and retrieval matches are leads, not proof of wrongdoing."))
    elems.append(Spacer(1, 8))

    elems.append(Paragraph("1. Evidence Inventory and Integrity References", h1))
    if not data["evidence"]:
        elems.append(P("No evidence files are attached to this case."))
    for e in data["evidence"]:
        elems.append(Paragraph(f"Evidence {e['evidence_id']}: {xml_escape(e['filename'])}", h3))
        elems.append(P(
            f"SHA-256 (stored at ingestion): {e['sha256']} | Size: {e['size_bytes']} bytes | Format: {e['source_format']} | "
            f"Status: {e['processing_status']} | Records: {e['record_count']} | Encrypted at rest: {e['encrypted_at_rest']} | "
            f"Device ID: {e['device_id']} | Ingested: {e['ingested_at']} | Duplicate of: {e['duplicate_of']}"
        ))
        elems.append(P("The hash above is the digest recorded at ingestion. Re-verification of the stored file is done with the integrity verify action."))
    elems.append(Paragraph("Custody chain (local hash-linked log)", h3))
    a = data["audit"]
    elems.append(P(
        f"Case custody events: {a['case_event_count']}. Global chain valid: {a['global_chain_valid']} "
        f"({a['global_event_count']} events, head {a['global_head_hash'][:16]}...). {a['limitation']}"
    ))
    elems.append(PageBreak())

    elems.append(Paragraph("2. Findings and Anomalies", h1))
    confirmed = [x for x in data["anomalies"] if x["review_status"] == "confirmed"]
    pending = [x for x in data["anomalies"] if x["review_status"] == "pending"]
    elems.append(P(f"Confirmed anomalies: {len(confirmed)}. Pending review: {len(pending)}."))
    for x in confirmed:
        elems.append(Paragraph(f"[{xml_escape(x['anomaly_type'])}] score={x['score']} method={xml_escape(x['method'])}", h3))
        elems.append(P(f"Explanation: {x['explanation']}"))
        elems.append(P(f"Observed: {x['observed_value']} | Baseline: {x['baseline']}"))
        elems.append(P(f"Source records: {x['record_ids']} | Evidence IDs: {x['evidence_ids']}"))
        elems.append(P(f"Limitations: {x['limitations']}"))
    if not confirmed:
        elems.append(P("No anomalies have been confirmed by an investigator."))

    elems.append(Paragraph("3. Extracted Entities (top 30 by frequency)", h1))
    if not data["entities"]:
        elems.append(P("No entities extracted."))
    for e in data["entities"]:
        ids = e["record_ids"][:12]
        more = "..." if len(e["record_ids"]) > 12 else ""
        elems.append(P(f"{e['entity_type']}: {e['value']} (normalized: {e['normalized_value']}), frequency {e['frequency']}, records {ids}{more}"))
    elems.append(PageBreak())

    elems.append(Paragraph("4. Evidence Records with Source References", h1))
    elems.append(P(f"Total records: {len(data['records'])}. Showing up to {MAX_PDF_RECORDS} records in time order. "
                   "'assumed_utc' means the source timestamp had no timezone and was treated as UTC for ordering only."))
    for r in data["records"][:MAX_PDF_RECORDS]:
        elems.append(Paragraph(
            f"Record {r['record_id']} | Evidence {r['evidence_id']} | {xml_escape(r['record_type'])} | "
            f"{xml_escape(r['source'])} | {r['source_locator'] or 'no locator'}", h3))
        elems.append(P(
            f"Timestamp original: {r['timestamp_original']} | UTC: {r['timestamp_utc']} | "
            f"Timezone: {r['timezone']} | Status: {r['timestamp_status']}"))
        elems.append(P(f"From: {r['sender']} To: {r['recipient']}"))
        elems.append(P(f"Content: {(r['content'] or '')[:400]}"))

    elems.append(Paragraph("5. Investigator Annotations (not original evidence)", h1))
    if not data["annotations"]:
        elems.append(P("No annotations recorded."))
    for n in data["annotations"]:
        elems.append(P(f"Note {n['note_id']} by user {n['user_id']} at {n['created_at']}: {n['content']}"))
    elems.append(Paragraph("6. Methodology and Limitations", h1))
    elems.append(P(
        "Ingestion computes SHA-256 over the original file. Parsing normalizes records but the original file is stored unchanged. "
        "Extraction uses regex and optional spaCy. Anomaly detection uses z-score, fixed thresholds, frequency analysis, and Isolation Forest. "
        "Search combines keyword coverage and optional semantic similarity. All results require human review."
    ))
    doc.build(elems)
    return buf.getvalue()


def _build_docx(data: dict, report_type: str, generated: str) -> bytes:
    from docx import Document
    buf = io.BytesIO()
    d = Document()
    c = data["case"]
    d.add_heading(f"UFDR Sentinel - {report_type.title()} Report", 0)
    d.add_paragraph(f"Case {c['case_id']} — {c['title']}")
    d.add_paragraph(f"Generated: {generated}")
    d.add_paragraph("Scope: automated investigative aid; not a certified forensic or legal document. Anomalies are leads, not proof.")
    d.add_heading("1. Evidence Inventory and Integrity References", level=1)
    for e in data["evidence"]:
        d.add_paragraph(
            f"Evidence {e['evidence_id']}: {e['filename']} | SHA-256: {e['sha256']} | Size: {e['size_bytes']} | "
            f"Format: {e['source_format']} | Records: {e['record_count']} | Encrypted: {e['encrypted_at_rest']} | Ingested: {e['ingested_at']}")
    a = data["audit"]
    d.add_paragraph(f"Custody: {a['case_event_count']} case events; global chain valid={a['global_chain_valid']}; {a['limitation']}")
    d.add_heading("2. Findings and Anomalies", level=1)
    confirmed = [x for x in data["anomalies"] if x["review_status"] == "confirmed"]
    for x in confirmed:
        d.add_paragraph(f"{x['anomaly_type']} (score {x['score']}, {x['method']}): {x['explanation']} "
                        f"Records: {x['record_ids']} Evidence: {x['evidence_ids']} Limitations: {x['limitations']}")
    if not confirmed:
        d.add_paragraph("No confirmed anomalies.")
    d.add_heading("3. Extracted Entities", level=1)
    for e in data["entities"]:
        d.add_paragraph(f"{e['entity_type']}: {e['value']} (freq {e['frequency']}, records {e['record_ids'][:10]})")
    d.add_heading("4. Evidence Records with Source References", level=1)
    for r in data["records"][:MAX_PDF_RECORDS]:
        d.add_paragraph(
            f"Record {r['record_id']} | Evidence {r['evidence_id']} | {r['source_locator']} | "
            f"{r['timestamp_original']} / {r['timestamp_utc']} ({r['timestamp_status']}) | {r['record_type']} | "
            f"{r['sender']} -> {r['recipient']} | {(r['content'] or '')[:300]}")
    d.add_heading("5. Investigator Annotations (not original evidence)", level=1)
    for n in data["annotations"]:
        d.add_paragraph(f"Note {n['note_id']} by user {n['user_id']} at {n['created_at']}: {n['content']}")
    if not data["annotations"]:
        d.add_paragraph("No annotations recorded.")
    d.add_heading("6. Methodology and Limitations", level=1)
    d.add_paragraph("Local hash-linked audit logs can be altered by a privileged actor. Synthetic evaluation does not establish real-world performance.")
    d.save(buf)
    return buf.getvalue()


def generate_report(db, case_id, report_type: str = "investigation", fmt: str = "pdf", created_by: int | None = None) -> dict:
    if fmt not in ("pdf", "docx", "json", "csv"):
        return {"error": f"unsupported format: {fmt}"}
    case = None
    if isinstance(case_id, int):
        case = db.query(Case).filter(Case.id == case_id).first()
    else:
        case = db.query(Case).filter(Case.case_id == str(case_id)).first()
    if not case:
        return {"error": "case not found"}

    data = _collect(db, case)
    now = datetime.now(timezone.utc)
    generated = now.strftime("%Y-%m-%d %H:%M:%S UTC")
    stamp = now.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    base = f"{case.case_id}_{report_type}_{stamp}"

    if fmt == "pdf":
        content = _build_pdf(data, report_type, generated)
    elif fmt == "docx":
        content = _build_docx(data, report_type, generated)
    elif fmt == "json":
        payload = {
            "tool": settings.app_name,
            "tool_version": settings.app_version,
            "report_type": report_type,
            "generated_at": now.isoformat(),
            "scope_limitations": "Automated investigative aid. Not a certified forensic or legal document. Anomalies and retrieval scores are leads, not proof.",
            **data,
        }
        content = json.dumps(payload, indent=2, default=str).encode("utf-8")
    else:  # csv
        output = io.StringIO()
        w = csv.writer(output)
        w.writerow([
            "case_id", "report_type", "generated_at", "record_id", "evidence_id", "evidence_sha256",
            "evidence_filename", "source_locator", "timestamp_original", "timestamp_utc", "timezone",
            "timestamp_status", "record_type", "source", "sender", "recipient", "content",
        ])
        ev_by_id = {e["evidence_id"]: e for e in data["evidence"]}
        for r in data["records"][:MAX_CSV_RECORDS]:
            ev = ev_by_id.get(r["evidence_id"], {})
            w.writerow([
                case.case_id, report_type, generated, r["record_id"], r["evidence_id"],
                ev.get("sha256", ""), ev.get("filename", ""), r["source_locator"],
                r["timestamp_original"] or "", r["timestamp_utc"] or "", r["timezone"] or "",
                r["timestamp_status"], r["record_type"], r["source"], r["sender"] or "",
                r["recipient"] or "", (r["content"] or "")[:2000],
            ])
        content = output.getvalue().encode("utf-8")

    return {"format": fmt, "filename": f"{base}.{fmt}", "content": content, "size_bytes": len(content)}

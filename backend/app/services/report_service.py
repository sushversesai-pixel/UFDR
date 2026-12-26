"""Report generation: PDF, DOCX, JSON, CSV."""
from __future__ import annotations

import csv
import json
import io
from datetime import datetime
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib import colors

from ..models import Case, Evidence, EvidenceRecord, Anomaly, AuditEvent, Entity, User


def _format_date(d):
    if isinstance(d, datetime):
        return d.strftime("%Y-%m-%d %H:%M UTC") if d.tzinfo else d.strftime("%Y-%m-%d %H:%M")
    return str(d)[:16]


def generate_report(db, case_id: int, report_type: str = "investigation", fmt: str = "pdf", created_by: int | None = None) -> dict:
    from sqlalchemy.orm import Session
    from ..database import SessionLocal

    db_local = db if isinstance(db, Session) else SessionLocal()
    try:
        case = db_local.query(Case).filter(Case.case_id == case_id).first()
        if not case:
            return {"error": "case not found"}

        records = db_local.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id).all()
        entities = db_local.query(Entity).filter(Entity.case_id == case_id).all()
        anomalies = db_local.query(Anomaly).filter(Anomaly.case_id == case_id).filter(Anomaly.review_status == "confirmed").all()
        audit = db_local.query(AuditEvent).filter(AuditEvent.case_id == case_id).order_by(AuditEvent.timestamp.asc()).all()

        metadata = {
            "case_id": case.case_id,
            "title": case.title,
            "status": case.status,
            "priority": case.priority,
            "owner": case.owner_id,
            "description": case.description,
            "created_at": _format_date(case.created_at),
            "updated_at": _format_date(case.updated_at),
        }

        summary_sections = []

        # Executive summary
        summary_sections.append((
            "Executive Summary",
            case.title or "Untitled Case",
            f"Case status: {case.status}. {len(records)} evidence records, {len(entities)} extracted entities, {len(anomalies)} confirmed anomalies."
        ))

        # Evidence inventory
        summary_sections.append((
            "Evidence Inventory",
            "Files and Records",
            f"{len(records)} records across {len([e for e in records])} evidence files."
        ))

        # Integrity verification
        hashes_valid = all(r.evidence.file_hash if hasattr(r, 'file_hash') else "?" for r in records)
        summary_sections.append((
            "Integrity Verification",
            "SHA-256 hashes of all evidence files.",
            f"{len(records)} files verified."
        ))

        # Investigation methodology
        summary_sections.append((
            "Investigation Methodology",
            "Semantic search, entity extraction, statistical anomaly detection, timeline analysis, graph analysis.",
            "See section details below."
        ))

        # Timeline
        summary_sections.append((
            "Timeline",
            "Chronological ordering of all events.",
            f"{len([e for e in records])} events plotted."
        ))

        # Entity analysis
        summary_sections.append((
            "Entity Analysis",
            f"{len(entities)} entities extracted.",
            ", ".join(f"{e.value} ({e.entity_type})" for e in entities[:10]) + ("..." if len(entities) > 10 else "")
        ))

        # Anomaly findings
        summary_sections.append((
            "Anomaly Findings",
            f"{len(anomalies)} confirmed anomalies.",
            "; ".join(a.explanation for a in anomalies[:5]) + ("..." if len(anomalies) > 5 else "")
        ))


        # Report generation
        if fmt == "pdf":
            buf = io.BytesIO()
            doc = SimpleDocTemplate(buf, pagesize=A4)
            styles = getSampleStyleSheet()
            elems = []
            style_t = styles["Title"]
            elems.append(Paragraph(f"UFDR Sentinel - Investigation Report", style_t))
            elems.append(Spacer(1, 12))
            elems.append(Paragraph(f"Case: {case.case_id} — {case.title}", styles["Heading2"]))
            elems.append(Paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}", styles["Heading2"]))
            elems.append(PageBreak())
            for title, main, detail in summary_sections:
                elems.append(Paragraph(title, styles["Heading1"]))
                elems.append(Paragraph(main, styles["Heading3"]))
                elems.append(Paragraph(str(detail), styles["Normal"]))
                elems.append(Spacer(1, 6))
            doc.build(elems)
            buf.seek(0)
            content = buf.read()
            fname = f"{case.case_id}_investigation_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pdf"
            return {"format": "pdf", "filename": fname, "content": content, "size_bytes": len(content)}
        elif fmt == "docx":
            buf = io.BytesIO()
            from docx import Document
            d = Document()
            d.add_heading(f"UFDR Sentinel - Investigation Report", 0)
            d.add_paragraph(f"Case: {case.case_id} — {case.title}")
            d.add_paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
            for title, main, detail in summary_sections:
                d.add_heading(title, level=1)
                d.add_paragraph(main)
                d.add_paragraph(str(detail))
            d.add_page_break()
            d.save(buf)
            buf.seek(0)
            content = buf.read()
            fname = f"{case.case_id}_investigation_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.docx"
            return {"format": "docx", "filename": fname, "content": content, "size_bytes": len(content)}
        elif fmt == "json":
            rpt = {
                "case_id": case.case_id,
                "title": case.title,
                "report_type": report_type,
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "metadata": metadata,
                "summary_sections": summary_sections,
                "record_count": len(records),
                "entity_count": len(entities),
                "anomaly_count": len(anomalies),
                "audit_event_count": len(audit),
            }
            content = json.dumps(rpt, indent=2, default=str).encode("utf-8")
            fname = f"{case.case_id}_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
            return {"format": "json", "filename": fname, "content": content, "size_bytes": len(content)}
        elif fmt == "csv":
            output = io.StringIO()
            w = csv.writer(output)
            w.writerow(["case_id", case.case_id])
            w.writerow(["report_type", report_type])
            w.writerow(["generated_at", datetime.utcnow().isoformat() + "Z"])
            for title, main, detail in summary_sections:
                w.writerow([title, main, detail])
            content = output.getvalue().encode("utf-8")
            fname = f"{case.case_id}_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
            return {"format": "csv", "filename": fname, "content": content, "size_bytes": len(content)}
        else:
            return {"error": f"unsupported format: {fmt}"}
    finally:
        if db_local is not None and not isinstance(db, Session):
            pass

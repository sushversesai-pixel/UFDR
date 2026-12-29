from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user, require_write_access, get_case_or_404
from ..models import Report
from ..services.report_service import generate_report
from ..services.hashing import sha256_bytes
from ..services.audit_service import append_event

settings = get_settings()
router = APIRouter()

MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "json": "application/json",
    "csv": "text/csv",
}


class ReportRequest(BaseModel):
    case_id: str
    report_type: str = "investigation"
    format: str = "pdf"
    sections: list[str] | None = None


@router.post("/cases/{case_id}/reports")
def create_report(case_id: str, req: ReportRequest, user=Depends(require_write_access), db: Session = Depends(get_db)):
    case = get_case_or_404(case_id, user, db)
    if req.format not in MIME:
        raise HTTPException(400, "Unsupported report format. Use pdf, docx, json, or csv.")
    if req.report_type not in ("investigation", "communication", "entity", "timeline"):
        raise HTTPException(400, "Unsupported report type.")
    result = generate_report(db, case.case_id, req.report_type, req.format, user.id)
    if "error" in result:
        raise HTTPException(400, result["error"])
    reports_dir = settings.data_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / result["filename"]
    path.write_bytes(result["content"])
    rhash = sha256_bytes(result["content"])
    rep = Report(case_id=case.id, report_type=req.report_type, format=req.format, filename=result["filename"],
                 stored_path=str(path), file_hash=rhash, size_bytes=result["size_bytes"], created_by=user.id)
    db.add(rep)
    db.commit()
    db.refresh(rep)
    append_event(db, "report_generated", case_id=case.id, actor_id=user.id, target_type="report", target_id=rep.id,
                 details={"format": req.format, "type": req.report_type, "filename": result["filename"], "sha256": rhash})
    return {"id": rep.id, "filename": rep.filename, "format": rep.format, "file_hash": rhash, "size_bytes": rep.size_bytes}


@router.get("/cases/{case_id}/reports")
def list_reports(case_id: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_or_404(case_id, user, db)
    reps = db.query(Report).filter(Report.case_id == case.id).order_by(Report.created_at.desc()).all()
    return [{"id": r.id, "filename": r.filename, "format": r.format, "report_type": r.report_type,
             "file_hash": r.file_hash, "size_bytes": r.size_bytes, "created_at": r.created_at.isoformat()} for r in reps]


@router.get("/cases/{case_id}/reports/{report_id}/download")
def download_report(case_id: str, report_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_or_404(case_id, user, db)
    rep = db.query(Report).filter(Report.id == report_id, Report.case_id == case.id).first()
    if not rep:
        raise HTTPException(404, "Report not found")
    p = Path(rep.stored_path)
    if not p.exists():
        raise HTTPException(404, "Report file missing")
    append_event(db, "report_downloaded", case_id=case.id, actor_id=user.id, target_type="report", target_id=rep.id)
    safe = rep.filename.replace('"', "")
    return Response(content=p.read_bytes(), media_type=MIME.get(rep.format, "application/octet-stream"),
                    headers={"Content-Disposition": f'attachment; filename="{safe}"', "X-Report-SHA256": rep.file_hash})

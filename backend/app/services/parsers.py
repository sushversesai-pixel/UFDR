"""Forensic format parsers with safety controls."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sqlite3
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import defusedxml.ElementTree as DET

from ..config import get_settings

settings = get_settings()


class ParserError(Exception):
    pass


def _safe_extract_zip(zip_path: Path, dest: Path) -> list[Path]:
    extracted: list[Path] = []
    total_size = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > settings.max_archive_entries:
            raise ParserError(f"Archive contains too many entries ({len(infos)})")
        # Check compression ratio
        total_uncompressed = sum(i.file_size for i in infos)
        total_compressed = sum(i.compress_size for i in infos) or 1
        if total_uncompressed / total_compressed > settings.max_compression_ratio:
            raise ParserError("Archive compression ratio exceeds safety limit (possible ZIP bomb)")
        if total_uncompressed > settings.max_extracted_bytes:
            raise ParserError("Extracted size exceeds limit")
        for info in infos:
            # Path traversal protection
            target = (dest / info.filename).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise ParserError(f"Unsafe archive path: {info.filename}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                written = 0
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    written += len(chunk)
                    total_size += len(chunk)
                    if total_size > settings.max_extracted_bytes:
                        raise ParserError("Extracted size exceeds limit")
                    out.write(chunk)
            extracted.append(target)
    return extracted


def detect_format(path: Path) -> str:
    name = path.name.lower()
    if name.endswith(".zip"):
        return "zip"
    if name.endswith(".csv"):
        return "csv"
    if name.endswith(".json"):
        return "json"
    if name.endswith(".xml"):
        return "xml"
    if name.endswith((".db", ".sqlite", ".sqlite3")):
        return "sqlite"
    # sniff
    try:
        with open(path, "rb") as f:
            head = f.read(512)
        if head.startswith(b"SQLite format 3"):
            return "sqlite"
        if head.lstrip().startswith(b"<"):
            return "xml"
        try:
            json.loads(head.decode("utf-8", errors="ignore") + "}")
            return "json"
        except Exception:
            pass
    except Exception:
        pass
    return "unknown"


def parse_csv(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            records.append({k: (v if v is not None else "") for k, v in row.items()})
            if len(records) >= settings.max_records_per_file:
                break
    return records


def parse_json(path: Path) -> list[dict[str, Any]]:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        data = json.load(f)
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        # find a list field
        items = None
        for v in data.values():
            if isinstance(v, list):
                items = v
                break
        if items is None:
            items = [data]
    else:
        items = [data]
    out = []
    for it in items:
        if isinstance(it, dict):
            out.append(it)
        else:
            out.append({"value": it})
        if len(out) >= settings.max_records_per_file:
            break
    return out


def parse_xml(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        tree = DET.parse(str(path))
    except Exception as e:
        raise ParserError(f"XML parse error: {e}")
    root = tree.getroot()
    # Each direct child element with fields becomes a record; fallback flatten
    for child in root:
        rec = {"tag": child.tag}
        # attributes
        for k, v in child.attrib.items():
            rec[k] = v
        # text
        text = (child.text or "").strip()
        if text:
            rec["text"] = text
        for sub in child:
            val = (sub.text or "").strip()
            if val:
                rec[sub.tag] = val
            else:
                rec[sub.tag] = sub.attrib
        records.append(rec)
        if len(records) >= settings.max_records_per_file:
            break
    if not records:
        # fallback: single record from root
        rec = {"tag": root.tag}
        for k, v in root.attrib.items():
            rec[k] = v
        records.append(rec)
    return records


def parse_sqlite(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        conn = sqlite3.connect(str(path))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for table in tables:
            if table.startswith("sqlite_"):
                continue
            try:
                cols = [c[1] for c in cur.execute(f'PRAGMA table_info("{table}")').fetchall()]
                rows = cur.execute(f'SELECT * FROM "{table}"').fetchall()
                for row in rows:
                    rec = {"_table": table}
                    for c in cols:
                        rec[c] = row[c]
                    records.append(rec)
                    if len(records) >= settings.max_records_per_file:
                        break
            except Exception:
                continue
            if len(records) >= settings.max_records_per_file:
                break
        conn.close()
    except Exception as e:
        raise ParserError(f"SQLite parse error: {e}")
    return records


def parse_file(path: Path) -> tuple[str, list[dict[str, Any]], list[Path]]:
    """Returns (format, records, extracted_files)."""
    fmt = detect_format(path)
    if fmt == "zip":
        extract_dir = path.parent / (path.stem + "_extracted")
        extract_dir.mkdir(parents=True, exist_ok=True)
        extracted = _safe_extract_zip(path, extract_dir)
        all_records: list[dict[str, Any]] = []
        for f in extracted:
            try:
                ffmt, recs, _ = parse_file(f)
                for r in recs:
                    r["_source_file"] = f.name
                all_records.extend(recs)
            except Exception:
                continue
        return "zip", all_records, extracted
    if fmt == "csv":
        return fmt, parse_csv(path), []
    if fmt == "json":
        return fmt, parse_json(path), []
    if fmt == "xml":
        return fmt, parse_xml(path), []
    if fmt == "sqlite":
        return fmt, parse_sqlite(path), []
    raise ParserError(f"Unsupported format: {fmt}")

"""Forensic format parsers with safety controls.

Supported: CSV, JSON, XML (defusedxml), SQLite (read-only immutable open), ZIP
(recursive with depth/size/entry/ratio limits and traversal protection).
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
import zipfile
from pathlib import Path
from typing import Any

import defusedxml.ElementTree as DET

from ..config import get_settings

settings = get_settings()
csv.field_size_limit(min(10 * 1024 * 1024, 2**31 - 1))

SUPPORTED_EXTENSIONS = {".zip", ".csv", ".json", ".xml", ".db", ".sqlite", ".sqlite3"}


class ParserError(Exception):
    pass


def _safe_zip_name(name: str) -> None:
    if "\x00" in name:
        raise ParserError("Unsafe archive entry name")
    if name.startswith(("/", "\\")) or (len(name) > 1 and name[1] == ":"):
        raise ParserError(f"Unsafe archive path: {name}")
    # Reject Windows drive-letter or absolute paths embedded anywhere.
    parts = name.replace("\\", "/").split("/")
    if any(p == ".." for p in parts):
        raise ParserError(f"Unsafe archive path: {name}")


def _safe_extract_zip(zip_path: Path, dest: Path, depth: int = 0) -> list[Path]:
    if depth >= settings.max_zip_depth:
        raise ParserError("Nested archive depth exceeds limit")
    extracted: list[Path] = []
    total_size = 0
    dest_root = dest.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > settings.max_archive_entries:
            raise ParserError(f"Archive contains too many entries ({len(infos)})")
        total_uncompressed = sum(i.file_size for i in infos)
        total_compressed = sum(i.compress_size for i in infos) or 1
        if total_uncompressed > settings.max_extracted_bytes:
            raise ParserError("Extracted size exceeds limit")
        if total_uncompressed / total_compressed > settings.max_compression_ratio:
            raise ParserError("Archive compression ratio exceeds safety limit (possible ZIP bomb)")
        for info in infos:
            _safe_zip_name(info.filename)
            target = (dest / info.filename).resolve()
            try:
                target.relative_to(dest_root)
            except ValueError:
                raise ParserError(f"Unsafe archive path: {info.filename}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            # Reject symlink entries explicitly.
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ParserError(f"Symlink entry not allowed: {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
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
    try:
        with open(path, "rb") as f:
            head = f.read(512)
        if head.startswith(b"SQLite format 3"):
            return "sqlite"
        stripped = head.lstrip()
        if stripped.startswith(b"<?xml") or stripped.startswith(b"<"):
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
        if reader.fieldnames is None:
            raise ParserError("CSV has no header row")
        for row in reader:
            records.append({k: (v if v is not None else "") for k, v in row.items() if k is not None})
            if len(records) >= settings.max_records_per_file:
                break
    return records


def parse_json(path: Path) -> list[dict[str, Any]]:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise ParserError(f"Invalid JSON: {exc}") from exc
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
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
        out.append(it if isinstance(it, dict) else {"value": it})
        if len(out) >= settings.max_records_per_file:
            break
    return out


def parse_xml(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        tree = DET.parse(str(path))
    except Exception as e:
        raise ParserError(f"XML parse error (unsafe or malformed XML is rejected): {e}")
    root = tree.getroot()
    for child in root:
        rec = {"tag": child.tag}
        for k, v in child.attrib.items():
            rec[k] = v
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
        rec = {"tag": root.tag}
        for k, v in root.attrib.items():
            rec[k] = v
        records.append(rec)
    return records


def _quote_ident(name: str) -> str:
    if "\x00" in name:
        raise ParserError("Unsafe SQLite identifier")
    return '"' + name.replace('"', '""') + '"'


def parse_sqlite(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        # Open read-only and immutable so crafted databases cannot write files or
        # load extensions/triggers with side effects.
        conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro&immutable=1", uri=True)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA query_only=ON")
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
        for table in tables:
            try:
                quoted = _quote_ident(str(table))
                cols = [c[1] for c in cur.execute(f"PRAGMA table_info({quoted})").fetchall()]
                if not cols:
                    continue
                rows = cur.execute(f"SELECT * FROM {quoted} LIMIT ?", (settings.max_records_per_file,)).fetchall()
                for row in rows:
                    rec = {"_table": str(table)}
                    for c in cols:
                        val = row[c]
                        if isinstance(val, (bytes, bytearray)):
                            val = val[:256].hex()
                        rec[str(c)] = val
                    records.append(rec)
                    if len(records) >= settings.max_records_per_file:
                        break
            except ParserError:
                raise
            except Exception:
                continue
            if len(records) >= settings.max_records_per_file:
                break
        conn.close()
    except ParserError:
        raise
    except Exception as e:
        raise ParserError(f"SQLite parse error: {e}")
    return records


def parse_file(path: Path, depth: int = 0) -> tuple[str, list[dict[str, Any]], list[Path]]:
    """Returns (format, records, extracted_files)."""
    fmt = detect_format(path)
    if fmt == "zip":
        extract_dir = path.parent / (path.stem + "_extracted")
        extract_dir.mkdir(parents=True, exist_ok=True)
        extracted = _safe_extract_zip(path, extract_dir, depth=depth)
        all_records: list[dict[str, Any]] = []
        for f in extracted:
            try:
                ffmt, recs, _ = parse_file(f, depth=depth + 1)
                for r in recs:
                    r["_source_file"] = f.name
                all_records.extend(recs)
            except ParserError:
                continue
            except Exception:
                continue
            if len(all_records) >= settings.max_records_per_file:
                all_records = all_records[:settings.max_records_per_file]
                break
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

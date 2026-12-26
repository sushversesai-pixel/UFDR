"""Entity extraction: regex patterns + optional spaCy."""
from __future__ import annotations

import re
from typing import Any

# Optional spaCy
_SPACY = None
try:
    import spacy  # type: ignore
    try:
        _SPACY = spacy.load("en_core_web_sm")
    except Exception:
        _SPACY = None
except Exception:
    _SPACY = None


def _add(entities: list[dict], etype: str, value: str) -> None:
    value = value.strip().strip(".,;:!?\"'()[]{}")
    if not value or len(value) < 2:
        return
    if any(e["type"] == etype and e["value"] == value for e in entities):
        return
    entities.append({"type": etype, "value": value})


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s\-]?)?(?:\(?\d{2,4}\)?[\s\-]?){2,4}\d{2,4}")
URL_RE = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
MONEY_RE = re.compile(r"(?:\$|€|£|₹|USD|EUR|GBP|INR)\s?\d[\d,\.]*|\d[\d,\.]*\s?(?:USD|EUR|GBP|INR|dollars|euros)")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?\b|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b")


def extract_entities(text: str) -> list[dict[str, str]]:
    entities: list[dict[str, str]] = []
    if not text:
        return entities

    for m in EMAIL_RE.finditer(text):
        _add(entities, "email", m.group(0))
    for m in URL_RE.finditer(text):
        _add(entities, "url", m.group(0))
    for m in IP_RE.finditer(text):
        _add(entities, "ip", m.group(0))
    for m in MONEY_RE.finditer(text):
        _add(entities, "financial", m.group(0))
    for m in DATE_RE.finditer(text):
        _add(entities, "date", m.group(0))

    # phone numbers: validate digit count
    for m in PHONE_RE.finditer(text):
        val = m.group(0)
        digits = re.sub(r"\D", "", val)
        if 7 <= len(digits) <= 15:
            _add(entities, "phone", val)

    # spaCy for persons/orgs/locations (if available)
    if _SPACY is not None:
        try:
            doc = _SPACY(text[:100000])
            for ent in doc.ents:
                label = ent.label_
                if label in ("PERSON",):
                    _add(entities, "person", ent.text)
                elif label in ("ORG",):
                    _add(entities, "organization", ent.text)
                elif label in ("GPE", "LOC"):
                    _add(entities, "location", ent.text)
                elif label in ("DATE", "TIME"):
                    _add(entities, "date", ent.text)
                elif label in ("MONEY",):
                    _add(entities, "financial", ent.text)
        except Exception:
            pass

    # Heuristic capitalized names if no spacy
    if _SPACY is None:
        # simple: sequences of 2-3 capitalized words
        for m in re.finditer(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b", text):
            _add(entities, "person", m.group(1))

    return entities

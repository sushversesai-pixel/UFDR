"""Entity extraction and normalization: regex patterns + optional spaCy."""
from __future__ import annotations

import re
from typing import Any

_SPACY = None
try:
    import spacy  # type: ignore

    try:
        _SPACY = spacy.load("en_core_web_sm")
    except Exception:
        _SPACY = None
except Exception:
    _SPACY = None


def normalize_entity(etype: str, value: str) -> str:
    """Stable normalization used for de-duplication and grouping."""
    v = " ".join(str(value).strip().split())
    if etype == "email":
        return v.lower()
    if etype == "phone":
        digits = re.sub(r"\D", "", v)
        return digits
    if etype == "url":
        v = re.sub(r"^https?://", "", v.lower())
        return v.rstrip("/")
    if etype == "ip":
        return v
    if etype == "financial":
        return v.upper().replace(" ", "")
    if etype == "date":
        return v.lower().replace(" t", " ")
    return v.lower().strip(".,;:!?\"'()[]{}")


def _add(entities: list[dict], etype: str, value: str) -> None:
    value = value.strip().strip(".,;:!?\"'()[]{}")
    if not value or len(value) < 2:
        return
    norm = normalize_entity(etype, value)
    if any(e["type"] == etype and e.get("normalized") == norm for e in entities):
        return
    entities.append({"type": etype, "value": value, "normalized": norm})


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<![\w-])(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?){2,4}\d{2,4}(?![\w-])")
URL_RE = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+")
IP_RE = re.compile(r"\b(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}\b")
MONEY_RE = re.compile(r"(?:[$€£₹]|USD|EUR|GBP|INR)\s?\d[\d,.]*|\d[\d,.]*\s?(?:USD|EUR|GBP|INR|dollars|euros)")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?\b|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b")
_ORDINAL_DATE_RE = re.compile(r"^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$")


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

    # Phone candidates: require 7-15 digits and either a leading + or separators,
    # so plain numbers/dates are less likely to be misclassified.
    for m in PHONE_RE.finditer(text):
        val = m.group(0).strip()
        digits = re.sub(r"\D", "", val)
        if not (7 <= len(digits) <= 15):
            continue
        if _ORDINAL_DATE_RE.match(val):
            continue
        if not (val.startswith("+") or re.search(r"[\s().-]", val)):
            continue
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", val):
            continue
        _add(entities, "phone", val)

    if _SPACY is not None:
        try:
            doc = _SPACY(text[:100000])
            for ent in doc.ents:
                label = ent.label_
                if label == "PERSON":
                    _add(entities, "person", ent.text)
                elif label == "ORG":
                    _add(entities, "organization", ent.text)
                elif label in ("GPE", "LOC"):
                    _add(entities, "location", ent.text)
                elif label in ("DATE", "TIME"):
                    _add(entities, "date", ent.text)
                elif label == "MONEY":
                    _add(entities, "financial", ent.text)
        except Exception:
            pass
    else:
        # Lightweight heuristic: two or three capitalized words.
        stop = {"The", "This", "That", "There", "They", "Please", "Thanks", "Hello", "Hey"}
        for m in re.finditer(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b", text):
            val = m.group(1)
            first = val.split()[0]
            if first in stop:
                continue
            _add(entities, "person", val)

    return entities

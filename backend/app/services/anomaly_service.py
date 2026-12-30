"""Anomaly detection: statistical + ML, explainable.

Anomalies are leads for review. A score is never proof of wrongdoing.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any

import numpy as np

try:  # optional dependency
    from sklearn.ensemble import IsolationForest  # type: ignore
    HAS_SKLEARN = True
except Exception:  # pragma: no cover - platform dependent
    IsolationForest = None
    HAS_SKLEARN = False

from ..models import Anomaly, EvidenceRecord

SCORE_BANDS = [(0.75, "high"), (0.45, "medium"), (0.0, "low")]


def _band(score: float) -> str:
    for threshold, label in SCORE_BANDS:
        if score >= threshold:
            return label
    return "low"


def _evidence_ids(records: list[EvidenceRecord]) -> list[int]:
    return sorted({r.evidence_id for r in records})


def _add(db, created: list, case_id: int, anomaly_type: str, recs: list[EvidenceRecord],
         observed: str, baseline: str, method: str, score: float, explanation: str,
         limitations: str, components: dict[str, Any] | None = None) -> None:
    score = float(max(0.0, min(1.0, score)))
    expl = explanation
    if components:
        expl += " Score components: " + ", ".join(f"{k}={v}" for k, v in components.items()) + f". Band: {_band(score)}."
    a = Anomaly(
        case_id=case_id,
        anomaly_type=anomaly_type,
        evidence_ids_json=json.dumps(_evidence_ids(recs)),
        record_ids_json=json.dumps([r.id for r in recs]),
        observed_value=observed,
        baseline=baseline,
        method=method,
        score=round(score, 4),
        explanation=expl,
        limitations=limitations + " An anomaly is a lead for review, not proof of criminal activity.",
        review_status="pending",
    )
    db.add(a)
    created.append(a)


def detect_anomalies(db, case_id: int, user_id: int | None = None) -> list[Anomaly]:
    records = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id).all()
    created: list[Anomaly] = []
    # Replace pending anomalies; keep reviewed/confirmed/dismissed ones.
    db.query(Anomaly).filter(Anomaly.case_id == case_id, Anomaly.review_status == "pending").delete()
    db.commit()

    if not records:
        return created

    # 1. Communication volume spikes by day (z-score)
    by_day: dict[str, list[EvidenceRecord]] = defaultdict(list)
    for r in records:
        if r.timestamp_utc:
            by_day[r.timestamp_utc.date().isoformat()].append(r)
    if len(by_day) >= 3:
        counts = np.array([len(v) for v in by_day.values()], dtype=float)
        mean = counts.mean()
        std = counts.std() if counts.std() > 0 else 1.0
        for day, recs in sorted(by_day.items()):
            c = len(recs)
            z = (c - mean) / std
            if z >= 2.0 and c >= 5:
                score = min(1.0, z / 5.0)
                _add(db, created, case_id, "communication_frequency_spike", recs,
                     observed=f"{c} records on {day}",
                     baseline=f"mean={mean:.1f}, std={std:.1f} (z={z:.2f})",
                     method="z-score on daily record counts",
                     score=score,
                     explanation=f"Communication volume on {day} ({c} records) is {z:.2f} standard deviations above the daily mean ({mean:.1f}).",
                     limitations="Based on daily counts of parsed records; small datasets may produce unreliable baselines.",
                     components={"z_score": round(float(z), 2), "normalized": round(score, 2)})

    # 2. Unusual communication hours (00:00-04:59)
    night_records = [r for r in records if r.timestamp_utc and r.timestamp_utc.hour < 5]
    night_ratio = len(night_records) / max(1, len(records))
    if night_ratio > 0.15 and len(night_records) >= 5:
        _add(db, created, case_id, "unusual_communication_time", night_records,
             observed=f"{len(night_records)} records between 00:00-04:59 ({night_ratio*100:.1f}%)",
             baseline="typical night ratio < 15%",
             method="rule-based threshold",
             score=min(1.0, night_ratio),
             explanation=f"{len(night_records)} records ({night_ratio*100:.1f}% of all) occurred between midnight and 05:00, above the 15% threshold.",
             limitations="Threshold is configurable; night activity may be legitimate for some users.",
             components={"night_ratio": round(night_ratio, 3)})

    # 3. Newly observed contacts (single interaction)
    contact_counter: Counter = Counter()
    contact_records: dict[str, list[EvidenceRecord]] = defaultdict(list)
    for r in records:
        for c in (r.sender, r.recipient):
            if c:
                contact_counter[c] += 1
                contact_records[c].append(r)
    new_contacts = [c for c, n in contact_counter.items() if n == 1]
    if new_contacts:
        recs = []
        for c in new_contacts:
            recs.extend(contact_records[c])
        _add(db, created, case_id, "newly_observed_contact", recs,
             observed=f"{len(new_contacts)} contacts with a single interaction",
             baseline="contacts with more than one interaction",
             method="frequency analysis",
             score=min(0.6, 0.3 + 0.05 * len(new_contacts)),
             explanation=f"{len(new_contacts)} contacts appeared in only one record, which may indicate newly observed relationships.",
             limitations="Single-interaction contacts are not inherently suspicious; requires investigator review.",
             components={"single_interaction_contacts": len(new_contacts)})

    # 4. Statistical outliers on numeric features (content length, hour, weekday).
    # Uses Isolation Forest when scikit-learn is available; otherwise a robust
    # z-score fallback keeps the feature available in lightweight environments.
    if len(records) >= 20:
        X, idx_map = [], []
        for r in records:
            if r.timestamp_utc is None:
                continue
            X.append([len(r.content or ""), r.timestamp_utc.hour, r.timestamp_utc.weekday()])
            idx_map.append(r)
        if len(X) >= 20:
            Xarr = np.array(X, dtype=float)
            means = Xarr.mean(axis=0)
            stds = Xarr.std(axis=0)
            stds[stds == 0] = 1
            Xn = (Xarr - means) / stds
            if HAS_SKLEARN and IsolationForest is not None:
                clf = IsolationForest(contamination=0.05, random_state=42)
                preds = clf.fit_predict(Xn)
                outliers = [idx_map[i] for i in range(len(idx_map)) if preds[i] == -1]
                method_used = "Isolation Forest"
            else:
                # Fallback: flag records whose max absolute standardized feature
                # value exceeds 2.5 standard deviations.
                outliers = [idx_map[i] for i in range(len(idx_map)) if float(np.max(np.abs(Xn[i]))) >= 2.5]
                method_used = "robust z-score fallback (scikit-learn unavailable)"
            if outliers:
                ratio = len(outliers) / max(1, len(records))
                _add(db, created, case_id, "statistical_outlier", outliers,
                     observed=f"{len(outliers)} records flagged",
                     baseline="Isolation Forest (contamination=0.05)" if method_used == "Isolation Forest" else "max |z| >= 2.5 standard deviations",
                     method=method_used,
                     score=min(1.0, ratio * 5),
                     explanation=f"{method_used} flagged {len(outliers)} records as statistical outliers based on content length, hour of day, and weekday.",
                     limitations="Unsupervised method; outliers may reflect benign variation.",
                     components={"outlier_ratio": round(ratio, 4), "features": "content_length,hour,weekday"})

    # 5. Financial reference concentration
    fin_records = []
    for r in records:
        try:
            ents = json.loads(r.entities_json or "[]")
        except Exception:
            ents = []
        if any(e.get("type") == "financial" for e in ents):
            fin_records.append(r)
    if len(fin_records) >= 3:
        ratio = len(fin_records) / max(1, len(records))
        _add(db, created, case_id, "financial_reference_cluster", fin_records,
             observed=f"{len(fin_records)} records with financial references",
             baseline=f"{len(records)} total records",
             method="entity frequency",
             score=min(0.9, 0.3 + ratio),
             explanation=f"{len(fin_records)} records contain financial references (money amounts, currency).",
             limitations="Financial mentions are common; requires contextual review.",
             components={"financial_ratio": round(ratio, 3), "record_count": len(fin_records)})

    db.commit()
    for a in created:
        db.refresh(a)
    return created

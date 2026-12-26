"""Anomaly detection: statistical + ML, explainable."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest

from ..models import Anomaly, EvidenceRecord


def _parse_dt(r) -> datetime | None:
    return r.timestamp_utc


def detect_anomalies(db, case_id: int, user_id: int | None = None) -> list[Anomaly]:
    records = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id).all()
    created: list[Anomaly] = []
    # Clear previous auto anomalies? Keep; only add new. For demo, we'll replace pending ones.
    db.query(Anomaly).filter(Anomaly.case_id == case_id, Anomaly.review_status == "pending").delete()
    db.commit()

    # 1. Communication frequency spikes by day
    by_day: dict[str, list[EvidenceRecord]] = defaultdict(list)
    for r in records:
        if r.timestamp_utc:
            by_day[r.timestamp_utc.date().isoformat()].append(r)
    if len(by_day) >= 3:
        counts = np.array([len(v) for v in by_day.values()], dtype=float)
        mean = counts.mean()
        std = counts.std() if counts.std() > 0 else 1.0
        for day, recs in by_day.items():
            c = len(recs)
            z = (c - mean) / std
            if z >= 2.0 and c >= 5:
                a = Anomaly(
                    case_id=case_id,
                    anomaly_type="communication_frequency_spike",
                    record_ids_json=json.dumps([r.id for r in recs]),
                    observed_value=f"{c} records on {day}",
                    baseline=f"mean={mean:.1f}, std={std:.1f} (z={z:.2f})",
                    method="z-score",
                    score=float(min(1.0, z / 5.0)),
                    explanation=f"Communication volume on {day} ({c} records) is {z:.2f} standard deviations above the daily mean ({mean:.1f}).",
                    limitations="Based on daily counts of parsed records; small datasets may produce unreliable baselines. An anomaly is a lead, not proof of misconduct.",
                    review_status="pending",
                )
                db.add(a)
                created.append(a)

    # 2. Unusual communication hours (night 00-05)
    hour_counts = Counter()
    night_records: list[EvidenceRecord] = []
    for r in records:
        if r.timestamp_utc and r.timestamp_utc.hour < 5:
            night_records.append(r)
            hour_counts[r.timestamp_utc.hour] += 1
    total = len(records) or 1
    night_ratio = len(night_records) / total
    if night_ratio > 0.15 and len(night_records) >= 5:
        a = Anomaly(
            case_id=case_id,
            anomaly_type="unusual_communication_time",
            record_ids_json=json.dumps([r.id for r in night_records[:100]]),
            observed_value=f"{len(night_records)} records between 00:00-04:59 ({night_ratio*100:.1f}%)",
            baseline=f"typical night ratio < 15%",
            method="rule-based threshold",
            score=float(min(1.0, night_ratio)),
            explanation=f"{len(night_records)} records ({night_ratio*100:.1f}% of all) occurred between midnight and 05:00, above the 15% threshold.",
            limitations="Threshold is configurable; night activity may be legitimate for some users.",
            review_status="pending",
        )
        db.add(a)
        created.append(a)

    # 3. Newly observed contacts: senders/recipients appearing once
    contact_counter = Counter()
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
        a = Anomaly(
            case_id=case_id,
            anomaly_type="newly_observed_contact",
            record_ids_json=json.dumps([r.id for r in recs[:100]]),
            observed_value=f"{len(new_contacts)} contacts with single interaction",
            baseline="contacts with >1 interaction",
            method="frequency analysis",
            score=0.4,
            explanation=f"{len(new_contacts)} contacts appeared in only one record, which may indicate newly observed relationships.",
            limitations="Single-interaction contacts are not inherently suspicious; requires investigator review.",
            review_status="pending",
        )
        db.add(a)
        created.append(a)

    # 4. Isolation Forest on numeric features (message length, hour) if enough data
    if len(records) >= 20:
        X = []
        idx_map = []
        for r in records:
            if r.timestamp_utc is None:
                continue
            X.append([len(r.content or ""), r.timestamp_utc.hour, r.timestamp_utc.weekday()])
            idx_map.append(r)
        if len(X) >= 20:
            Xarr = np.array(X, dtype=float)
            # normalize
            means = Xarr.mean(axis=0)
            stds = Xarr.std(axis=0)
            stds[stds == 0] = 1
            Xn = (Xarr - means) / stds
            clf = IsolationForest(contamination=0.05, random_state=42)
            preds = clf.fit_predict(Xn)
            scores = clf.decision_function(Xn)
            outliers = [idx_map[i] for i in range(len(idx_map)) if preds[i] == -1]
            if outliers:
                a = Anomaly(
                    case_id=case_id,
                    anomaly_type="statistical_outlier",
                    record_ids_json=json.dumps([r.id for r in outliers[:100]]),
                    observed_value=f"{len(outliers)} records flagged",
                    baseline="Isolation Forest (contamination=0.05)",
                    method="Isolation Forest",
                    score=float(min(1.0, len(outliers) / max(1, len(records)) * 5)),
                    explanation=f"Isolation Forest flagged {len(outliers)} records as statistical outliers based on content length, hour of day, and weekday.",
                    limitations="Unsupervised method; outliers may reflect benign variation. Not evidence of wrongdoing.",
                    review_status="pending",
                )
                db.add(a)
                created.append(a)

    # 5. Financial reference concentration
    fin_records = [r for r in records if any(e.get("type") == "financial" for e in json.loads(r.entities_json or "[]"))]
    if len(fin_records) >= 3:
        a = Anomaly(
            case_id=case_id,
            anomaly_type="financial_reference_cluster",
            record_ids_json=json.dumps([r.id for r in fin_records[:100]]),
            observed_value=f"{len(fin_records)} records with financial references",
            baseline="records without financial references",
            method="entity frequency",
            score=0.5,
            explanation=f"{len(fin_records)} records contain financial references (money amounts, currency).",
            limitations="Financial mentions are common; requires contextual review.",
            review_status="pending",
        )
        db.add(a)
        created.append(a)

    db.commit()
    for a in created:
        db.refresh(a)
    return created

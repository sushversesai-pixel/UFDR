"""Optional AI component tests: Isolation Forest, reproducibility, fallback.

The semantic retrieval test lives in test_analysis.py and runs when
UFDR_TEST_SEMANTIC=1. These tests cover the anomaly ML path and fallback.
"""
from __future__ import annotations

import pytest

from app.services import anomaly_service
from app.services.anomaly_service import detect_anomalies
from app.database import SessionLocal
from app.models import Case, User


def _demo_case_id(client, headers, seed):
    r = client.post("/api/demo/generate", json={"size": "small", "seed": seed}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["case_id"]


@pytest.mark.skipif(not anomaly_service.HAS_SKLEARN, reason="scikit-learn not available")
def test_isolation_forest_path_runs_and_is_reproducible(client, admin_headers):
    cid = _demo_case_id(client, admin_headers, seed=301)
    assert client.post(f"/api/cases/{cid}/anomalies/detect", headers=admin_headers).status_code == 200
    first = client.get(f"/api/cases/{cid}/anomalies", headers=admin_headers).json()
    stat = [a for a in first if a["anomaly_type"] == "statistical_outlier"]
    assert stat, "expected a statistical_outlier anomaly on the demo dataset"
    a = stat[0]
    assert a["method"] == "Isolation Forest"
    assert 0.0 <= a["score"] <= 1.0
    assert "outlier_ratio" in a["explanation"] and "Band:" in a["explanation"]
    assert "not proof" in a["limitations"].lower()
    assert a["record_ids"] and a["evidence_ids"]

    # Re-run detection: deterministic random_state gives the same score and count.
    assert client.post(f"/api/cases/{cid}/anomalies/detect", headers=admin_headers).status_code == 200
    second = client.get(f"/api/cases/{cid}/anomalies", headers=admin_headers).json()
    stat2 = [x for x in second if x["anomaly_type"] == "statistical_outlier"]
    assert stat2 and stat2[0]["score"] == a["score"]
    assert stat2[0]["observed_value"] == a["observed_value"]


def test_fallback_when_sklearn_unavailable(client, admin_headers, monkeypatch):
    cid = _demo_case_id(client, admin_headers, seed=302)
    monkeypatch.setattr(anomaly_service, "HAS_SKLEARN", False)
    assert client.post(f"/api/cases/{cid}/anomalies/detect", headers=admin_headers).status_code == 200
    anomalies = client.get(f"/api/cases/{cid}/anomalies", headers=admin_headers).json()
    types = {a["anomaly_type"] for a in anomalies}
    assert "newly_observed_contact" in types
    stat = [a for a in anomalies if a["anomaly_type"] == "statistical_outlier"]
    if stat:
        assert "z-score fallback" in stat[0]["method"]
        assert "max |z|" in stat[0]["baseline"]


def test_small_dataset_and_missing_timestamps_do_not_crash(client, admin_headers, new_case):
    cid = new_case("Small IF case")
    # 3 records only: below the 20-record threshold for the statistical model.
    csv = ("sender,recipient,content,timestamp\n"
           "A,B,one,2024-01-01T10:00:00Z\n"
           "A,B,two,2024-01-02T10:00:00Z\n"
           "C,D,no timestamp,\n")
    r = client.post(f"/api/cases/{cid}/evidence/upload",
                    files={"file": ("small.csv", csv.encode(), "text/csv")}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["status"] == "completed"
    assert client.post(f"/api/cases/{cid}/anomalies/detect", headers=admin_headers).status_code == 200
    anomalies = client.get(f"/api/cases/{cid}/anomalies", headers=admin_headers).json()
    assert all(a["anomaly_type"] != "statistical_outlier" for a in anomalies)


def test_missing_data_mixed_with_model_records(client, admin_headers, new_case):
    """Demo case plus extra records without timestamps should still run the model path."""
    cid = _demo_case_id(client, admin_headers, seed=303)
    csv = "sender,content,timestamp\nNoTime,row without timestamp,\n"
    r = client.post(f"/api/cases/{cid}/evidence/upload",
                    files={"file": ("notime.csv", csv.encode(), "text/csv")}, headers=admin_headers)
    assert r.status_code == 200
    assert client.post(f"/api/cases/{cid}/anomalies/detect", headers=admin_headers).status_code == 200
    anomalies = client.get(f"/api/cases/{cid}/anomalies", headers=admin_headers).json()
    for a in anomalies:
        assert "not proof" in a["limitations"].lower()
        assert all(isinstance(r, int) for r in a["record_ids"])


def test_direct_isolation_forest_scores_and_ground_truth_signal():
    """Unit-level check of the Isolation Forest model itself, if installed."""
    if not anomaly_service.HAS_SKLEARN:
        pytest.skip("scikit-learn not available")
    import numpy as np
    from sklearn.ensemble import IsolationForest

    rng = np.random.RandomState(7)
    normal = rng.normal(0, 1, size=(60, 3))
    outlier = np.array([[12.0, 12.0, 12.0]])
    X = np.vstack([normal, outlier])
    clf = IsolationForest(contamination=0.05, random_state=42).fit(X)
    preds = clf.fit_predict(X)
    assert preds[-1] == -1, "the injected extreme point must be flagged"
    scores = clf.score_samples(X)
    assert scores[-1] < scores[:-1].mean()
    # Determinism
    clf2 = IsolationForest(contamination=0.05, random_state=42).fit(X)
    assert np.allclose(scores, clf2.score_samples(X))

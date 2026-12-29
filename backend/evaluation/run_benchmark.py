"""Reproducible evaluation benchmark for UFDR Sentinel.

This script runs against an isolated temporary database and synthetic data only.
It measures real backend behaviour through the public HTTP API. It prints a JSON
report and can write it to a file.

Usage (from the backend directory):
    python evaluation/run_benchmark.py
    python evaluation/run_benchmark.py --out evaluation/results_local.json

The dataset is small and synthetic. Metrics describe this dataset only. They
are not a claim about accuracy on real UFDR evidence.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path

# Isolate data and force a deterministic, zero-cost configuration BEFORE imports.
_TMP = Path(tempfile.mkdtemp(prefix="ufdr_eval_"))
os.environ["UFDR_DATA_DIR"] = str(_TMP / "data")
os.environ["UFDR_UPLOAD_DIR"] = str(_TMP / "uploads")
os.environ["UFDR_VECTOR_DIR"] = str(_TMP / "vectors")
os.environ["UFDR_ENV"] = "local"
os.environ["UFDR_JWT_SECRET"] = "evaluation-secret-value-that-is-long-enough-1234567890"
os.environ["UFDR_ADMIN_EMAIL"] = "admin@ufdr.local"
os.environ["UFDR_ADMIN_PASSWORD"] = "EvalAdmin!2026"
os.environ["UFDR_ALLOW_SELF_REGISTRATION"] = "false"
# --mode hybrid runs the optional embedding model (uses cached model, CPU only).
_EVAL_MODE = "lightweight"
if "--mode" in sys.argv:
    try:
        _EVAL_MODE = sys.argv[sys.argv.index("--mode") + 1]
    except IndexError:
        pass
os.environ["UFDR_LIGHTWEIGHT_MODE"] = "true" if _EVAL_MODE == "lightweight" else "false"
os.environ["UFDR_RATE_LIMIT_PER_MINUTE"] = "1000000"
os.environ["UFDR_LOGIN_RATE_LIMIT_PER_MINUTE"] = "1000000"
os.environ["UFDR_OLLAMA_URL"] = ""

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services.search_service import ai_mode  # noqa: E402

ADMIN_EMAIL = os.environ["UFDR_ADMIN_EMAIL"]
ADMIN_PASSWORD = os.environ["UFDR_ADMIN_PASSWORD"]

# Controlled synthetic dataset with known expected answers.
CONTROLLED_RECORDS = [
    {"type": "message", "sender": "+15550101111", "recipient": "alice@example.com",
     "content": "Wire transfer of $9,500 to account 99887766 is urgent", "timestamp": "2024-05-01T02:15:00Z", "source": "SMS"},
    {"type": "message", "sender": "+15550101112", "recipient": "bob@example.com",
     "content": "Contact alice@example.com or call +1 (555) 010-1234 about the meeting.", "timestamp": "2024-05-01T09:00:00Z", "source": "SMS"},
    {"type": "message", "sender": "carol@example.com", "recipient": "bob@example.com",
     "content": "Please confirm the wire transfer receipt", "timestamp": "2024-05-01T11:30:00Z", "source": "Email"},
    {"type": "call", "sender": "+15550102222", "recipient": "+15550101111",
     "content": "Call to +1 555 010 2222 about the delivery", "timestamp": "2024-05-01T12:00:00Z", "source": "CallLog"},
    {"type": "location", "sender": None, "recipient": None,
     "content": "Location recorded: New York Office", "timestamp": "2024-05-01T13:00:00Z", "source": "GPS",
     "latitude": 40.7128, "longitude": -74.0060, "location": "New York Office"},
    {"type": "location", "sender": None, "recipient": None,
     "content": "Location recorded: Los Angeles Warehouse", "timestamp": "2024-05-01T13:30:00Z", "source": "GPS",
     "latitude": 34.0522, "longitude": -118.2437, "location": "Los Angeles Warehouse"},
    {"type": "message", "sender": "unknown@newcontact.example", "recipient": "alice@example.com",
     "content": "One-time message from a new contact", "timestamp": "2024-05-02T04:00:00Z", "source": "Email"},
    {"type": "message", "sender": "bob@example.com", "recipient": "alice@example.com",
     "content": "Invoice 123 attached", "timestamp": "2024-05-02T10:00:00Z", "source": "Email"},
]

SEARCH_GROUND_TRUTH = {
    "wire transfer": [1, 3],
    "delivery call": [4],
    "invoice attached": [8],
}

EXPECTED_EMAILS = {"alice@example.com", "bob@example.com", "carol@example.com", "unknown@newcontact.example"}
EXPECTED_PHONE_DIGITS = "15550101234"


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return round(s[idx], 3)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="")
    parser.add_argument("--mode", choices=["lightweight", "hybrid"], default=_EVAL_MODE)
    args = parser.parse_args()

    tracemalloc.start()
    report: dict = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "ai_mode": ai_mode(),
            "requested_mode": args.mode,
            "lightweight_mode": os.environ.get("UFDR_LIGHTWEIGHT_MODE"),
            "ollama": "disabled",
            "data": "synthetic",
        },
        "notes": [
            "All data is synthetic and fictional.",
            "Latency is measured on this machine only and is not a general performance guarantee.",
            "Peak Python memory is measured with tracemalloc; it excludes native library allocations.",
        ],
    }

    with TestClient(app) as client:
        r = client.post("/api/auth/login", data={"username": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        assert r.status_code == 200, r.text
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

        # ---- Controlled dataset upload ----
        r = client.post("/api/cases", json={"title": "Evaluation controlled case", "case_id": "EVAL-CONTROLLED"}, headers=headers)
        assert r.status_code == 200, r.text
        case_id = r.json()["case_id"]
        payload = json.dumps(CONTROLLED_RECORDS).encode("utf-8")
        t0 = time.perf_counter()
        r = client.post(f"/api/cases/{case_id}/evidence/upload",
                        files={"file": ("controlled.json", payload, "application/json")}, headers=headers)
        ingest_seconds = time.perf_counter() - t0
        assert r.status_code == 200 and r.json()["status"] == "completed", r.text
        ingested = r.json()["record_count"]
        report["ingestion_controlled"] = {
            "records": ingested,
            "elapsed_seconds": round(ingest_seconds, 4),
            "records_per_second": round(ingested / ingest_seconds, 1) if ingest_seconds > 0 else None,
        }

        records = client.get(f"/api/cases/{case_id}/records", params={"limit": 500}, headers=headers).json()
        id_map: dict[int, int] = {}
        for rec in records["records"]:
            # Map 1-based synthetic index to API record id by matching content.
            for i, orig in enumerate(CONTROLLED_RECORDS, start=1):
                if rec["content"] == orig["content"] and rec["record_type"] == orig["type"]:
                    id_map.setdefault(i, rec["id"])
        api_to_idx = {v: k for k, v in id_map.items()}

        # ---- Search metrics (top 5) ----
        search_metrics = {}
        precisions, recalls, reciprocal_ranks = [], [], []
        for query, relevant in SEARCH_GROUND_TRUTH.items():
            res = client.get(f"/api/cases/{case_id}/search", params={"q": query, "limit": 5}, headers=headers).json()
            got = [api_to_idx.get(x["id"]) for x in res["results"]]
            got = [g for g in got if g is not None]
            relevant_set = set(relevant)
            hits = sum(1 for g in got if g in relevant_set)
            p5 = hits / 5.0 if got else 0.0
            r5 = hits / len(relevant_set)
            rr = 0.0
            for rank, g in enumerate(got, start=1):
                if g in relevant_set:
                    rr = 1.0 / rank
                    break
            precisions.append(p5); recalls.append(r5); reciprocal_ranks.append(rr)
            search_metrics[query] = {"relevant_ids": relevant, "returned_top5": got,
                                     "precision_at_5": round(p5, 3), "recall_at_5": round(r5, 3), "reciprocal_rank": round(rr, 3)}
        report["search"] = {
            "per_query": search_metrics,
            "precision_at_5_mean": round(statistics.mean(precisions), 3),
            "recall_at_5_mean": round(statistics.mean(recalls), 3),
            "mrr": round(statistics.mean(reciprocal_ranks), 3),
            "definition": "Top-5 results from GET /api/cases/{case_id}/search compared with hand-labelled synthetic records.",
        }

        # ---- Entity extraction ----
        entities = client.get(f"/api/cases/{case_id}/entities", headers=headers).json()
        emails = {e["normalized_value"] for e in entities if e["entity_type"] == "email"}
        phones = {e["normalized_value"] for e in entities if e["entity_type"] == "phone"}
        tp_email = len(emails & EXPECTED_EMAILS)
        email_precision = tp_email / len(emails) if emails else 0.0
        email_recall = tp_email / len(EXPECTED_EMAILS)
        phone_hit = EXPECTED_PHONE_DIGITS in phones
        report["entities"] = {
            "entity_types_found": sorted({e["entity_type"] for e in entities}),
            "email_precision": round(email_precision, 3),
            "email_recall": round(email_recall, 3),
            "email_f1": round(2 * email_precision * email_recall / (email_precision + email_recall), 3) if (email_precision + email_recall) > 0 else 0.0,
            "expected_emails": sorted(EXPECTED_EMAILS),
            "extracted_emails": sorted(emails),
            "expected_phone_found": phone_hit,
            "definition": "Email precision/recall against the 4 email addresses placed in the controlled dataset. Phone check is exact-match on one known number.",
        }

        # ---- Location impossible travel ----
        loc = client.get(f"/api/cases/{case_id}/locations", headers=headers).json()
        report["locations"] = {
            "mapped_events": loc["total"],
            "transitions": len(loc["transitions"]),
            "impossible_travel_flags": len(loc["impossible_travel_flags"]),
            "expected_pair_flagged": any(
                f["from_record_id"] == id_map.get(5) and f["to_record_id"] == id_map.get(6)
                for f in loc["impossible_travel_flags"]
            ),
            "definition": "One known impossible-travel pair (New York to Los Angeles in 30 minutes) was inserted in the controlled dataset.",
        }

        # ---- Anomaly detection ----
        det = client.post(f"/api/cases/{case_id}/anomalies/detect", headers=headers).json()
        anomalies = client.get(f"/api/cases/{case_id}/anomalies", headers=headers).json()
        anomaly_types = {}
        for a in anomalies:
            anomaly_types[a["anomaly_type"]] = anomaly_types.get(a["anomaly_type"], 0) + 1
        report["anomalies"] = {
            "created": det.get("created", 0),
            "types": anomaly_types,
            "contains_new_contact_or_frequency_signal": any(
                t in anomaly_types for t in ("newly_observed_contact", "communication_frequency_spike", "unusual_hours")
            ),
            "definition": "Counts of anomalies produced on the controlled dataset. No precision/recall claim is made because the dataset is very small.",
        }

        # ---- Assistant citations ----
        q = "wire transfer urgent"
        ans = client.post(f"/api/cases/{case_id}/assistant/ask", json={"question": q}, headers=headers).json()
        citations = ans.get("citations", [])
        valid_ids = {rec["id"] for rec in records["records"]}
        valid = sum(1 for c in citations if c["record_id"] in valid_ids and c.get("source_locator") is not None)
        grounded = sum(1 for c in citations if any(t in (c.get("snippet") or "").lower() for t in ("wire", "transfer", "urgent")))
        report["assistant"] = {
            "question": q,
            "mode": ans.get("mode"),
            "citations": len(citations),
            "citation_validity": round(valid / len(citations), 3) if citations else 0.0,
            "citation_term_grounding": round(grounded / len(citations), 3) if citations else 0.0,
            "insufficient_evidence": ans.get("insufficient_evidence"),
            "definition": "Citation validity: cited record exists in the case and has a source locator. Grounding: snippet contains a query term. This is not a factuality score.",
        }

        # ---- Latency ----
        lat = {}
        for label, method, path, kwargs in [
            ("search", "get", f"/api/cases/{case_id}/search", {"params": {"q": "wire transfer", "limit": 20}}),
            ("timeline", "get", f"/api/cases/{case_id}/timeline", {}),
            ("locations", "get", f"/api/cases/{case_id}/locations", {}),
            ("graph", "get", f"/api/cases/{case_id}/graph", {}),
        ]:
            times = []
            for _ in range(10):
                t0 = time.perf_counter()
                rr = client.request(method, path, headers=headers, **kwargs)
                times.append((time.perf_counter() - t0) * 1000)
                assert rr.status_code == 200, rr.text
            lat[label] = {"runs": len(times), "p50_ms": percentile(times, 50), "p95_ms": percentile(times, 95)}
        report["latency_controlled_case"] = lat

        # ---- Demo synthetic case: generation, throughput, report formats ----
        t0 = time.perf_counter()
        gen = client.post("/api/demo/generate", json={"size": "small", "seed": 42}, headers=headers).json()
        gen_seconds = time.perf_counter() - t0
        demo_case = gen["case_id"]
        report["synthetic_demo_case"] = {
            "size": "small",
            "seed": 42,
            "records": gen["records"],
            "generate_and_ingest_seconds": round(gen_seconds, 4),
            "records_per_second": round(gen["records"] / gen_seconds, 1) if gen_seconds > 0 else None,
            "note": "Time includes deterministic data generation, JSON serialisation, ingestion, entity extraction and indexing.",
        }

        search_times = []
        for _ in range(10):
            t0 = time.perf_counter()
            rr = client.get(f"/api/cases/{demo_case}/search", params={"q": "financial transfer", "limit": 20}, headers=headers)
            search_times.append((time.perf_counter() - t0) * 1000)
            assert rr.status_code == 200
        report["latency_demo_case"] = {
            "search_runs": 10,
            "search_p50_ms": percentile(search_times, 50),
            "search_p95_ms": percentile(search_times, 95),
        }

        report_times = {}
        for fmt in ("pdf", "docx", "json", "csv"):
            t0 = time.perf_counter()
            rr = client.post(f"/api/cases/{demo_case}/reports",
                             json={"case_id": demo_case, "report_type": "investigation", "format": fmt}, headers=headers)
            elapsed = (time.perf_counter() - t0) * 1000
            assert rr.status_code == 200, rr.text
            report_times[fmt] = {"ms": round(elapsed, 2), "bytes": rr.json()["size_bytes"]}
        report["report_generation_demo_case"] = report_times

        # ---- Audit chain ----
        chain = client.get("/api/audit/verify", headers=headers).json()
        report["audit_chain"] = {"valid": chain.get("valid"), "event_count": chain.get("event_count")}

    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    report["memory"] = {
        "python_peak_mb": round(peak / (1024 * 1024), 2),
        "python_current_mb": round(current / (1024 * 1024), 2),
    }

    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

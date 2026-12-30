"""Semantic embeddings and FAISS vector index (lazy, CPU, optional)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from ..config import get_settings

settings = get_settings()

_MODEL = None
_MODEL_ERROR: str | None = None
_FAISS = None
try:
    import faiss  # type: ignore

    _FAISS = faiss
except Exception:
    _FAISS = None


def get_model():
    global _MODEL, _MODEL_ERROR
    if settings.lightweight_mode:
        return None
    if _MODEL is not None:
        return _MODEL
    if _MODEL_ERROR is not None:
        return None
    try:
        from sentence_transformers import SentenceTransformer
        _MODEL = SentenceTransformer(settings.embedding_model)
        return _MODEL
    except Exception as e:
        _MODEL_ERROR = str(e)
        return None


def semantic_available() -> bool:
    return _FAISS is not None and get_model() is not None and not settings.lightweight_mode


def _index_path(case_id: int) -> Path:
    return settings.vector_dir / f"case_{case_id}.faiss"


def _meta_path(case_id: int) -> Path:
    return settings.vector_dir / f"case_{case_id}.json"


def embed_texts(texts: list[str]) -> np.ndarray | None:
    model = get_model()
    if model is None:
        return None
    if not texts:
        return np.zeros((0, 384), dtype="float32")
    vecs = model.encode(texts, batch_size=settings.embedding_batch_size, show_progress_bar=False, normalize_embeddings=True)
    return np.asarray(vecs, dtype="float32")


def index_records(case_id: int, records: list[Any]) -> None:
    if _FAISS is None:
        return
    texts = [r.normalized_content or r.content for r in records]
    if not texts:
        return
    vecs = embed_texts(texts)
    if vecs is None:
        return
    dim = vecs.shape[1]
    index = _FAISS.IndexFlatIP(dim)
    index.add(vecs)
    _FAISS.write_index(index, str(_index_path(case_id)))
    meta = [{"record_id": r.id, "text": (r.normalized_content or r.content)[:500]} for r in records]
    _meta_path(case_id).write_text(json.dumps(meta), encoding="utf-8")


def search_semantic(case_id: int, query: str, top_k: int = 20) -> list[dict[str, Any]]:
    if _FAISS is None or not _index_path(case_id).exists() or not _meta_path(case_id).exists():
        return []
    model = get_model()
    if model is None:
        return []
    try:
        index = _FAISS.read_index(str(_index_path(case_id)))
        meta = json.loads(_meta_path(case_id).read_text(encoding="utf-8"))
    except Exception:
        return []
    qv = embed_texts([query])
    if qv is None or index.ntotal == 0:
        return []
    D, I = index.search(qv, min(max(top_k, 1), index.ntotal))
    out = []
    for score, idx in zip(D[0], I[0]):
        if idx < 0 or idx >= len(meta):
            continue
        out.append({"record_id": meta[idx]["record_id"], "score": float(score)})
    return out


def rebuild_index(db, case_id: int) -> dict:
    from ..models import EvidenceRecord
    recs = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case_id).all()
    if recs and semantic_available():
        index_records(case_id, recs)
    return {"records": len(recs), "available": semantic_available(), "mode": "hybrid" if semantic_available() else "keyword-only"}

"""Truy xuất chunk: FAISS dense search + lọc/boost theo metadata ngành và chủ đề."""

import json
from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from src.rag.query_analyzer import QueryAnalysis

TOPIC_BOOST = 0.05


@dataclass
class RetrievedChunk:
    chunk_id: str
    text: str
    metadata: dict
    score: float


class Retriever:
    def __init__(self, index_dir: Path, model_name: str):
        meta = json.loads((index_dir / "metadata.json").read_text(encoding="utf-8"))
        if meta["embedding_model"] != model_name:
            raise ValueError(
                f"Index được build bằng {meta['embedding_model']} nhưng cấu hình là {model_name}. "
                "Chạy lại: python ingestion_pipeline.py"
            )
        self.records = meta["records"]
        self.index = faiss.read_index(str(index_dir / "index.faiss"))
        self.model = SentenceTransformer(model_name)
        self.query_prefix = "query: " if "e5" in model_name.lower() else ""

    @property
    def program_names(self) -> dict[str, str]:
        return {
            r["metadata"]["program_no"]: r["metadata"]["program_name"]
            for r in self.records
            if r["metadata"].get("program_no")
        }

    def _cosine_all(self, query: str) -> np.ndarray:
        q = self.model.encode([self.query_prefix + query], normalize_embeddings=True).astype(np.float32)
        # Kho nhỏ (~200 chunk) nên lấy điểm của toàn bộ rồi lọc theo metadata.
        scores, ids = self.index.search(q, self.index.ntotal)
        out = np.empty(self.index.ntotal, dtype=np.float32)
        out[ids[0]] = scores[0]
        return out

    def retrieve(self, query: str, analysis: QueryAnalysis, top_k: int, threshold: float) -> list[RetrievedChunk]:
        cosine = self._cosine_all(query)
        candidates = []
        for i, rec in enumerate(self.records):
            md = rec["metadata"]
            score = float(cosine[i])
            if md.get("topic") in analysis.topics:
                score += TOPIC_BOOST
            candidates.append(RetrievedChunk(rec["chunk_id"], rec["text"], md, score))

        if analysis.program_nos:
            # Đã biết ngành: chỉ lấy chunk của ngành đó, không áp ngưỡng (đúng ngành là đủ liên quan).
            wanted = set(analysis.program_nos)
            pool = [c for c in candidates if c.metadata.get("program_no") in wanted]
            pool.sort(key=lambda c: -c.score)
            per_program = max(2, top_k // len(wanted))
            picked: list[RetrievedChunk] = []
            for no in analysis.program_nos:
                picked.extend([c for c in pool if c.metadata["program_no"] == no][:per_program])
            return sorted(picked, key=lambda c: -c.score)

        pool = [c for c in candidates if c.score >= threshold]
        pool.sort(key=lambda c: -c.score)
        return pool[:top_k]

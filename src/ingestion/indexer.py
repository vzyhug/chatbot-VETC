"""Embedding chunk và lưu FAISS index + metadata."""

import json
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from src.ingestion.section_chunker import Chunk


def _is_e5(model_name: str) -> bool:
    return "e5" in model_name.lower()


class VectorIndexer:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def build(self, chunks: list[Chunk], out_dir: Path) -> None:
        prefix = "passage: " if _is_e5(self.model_name) else ""
        vectors = self.model.encode(
            [prefix + c.text for c in chunks],
            normalize_embeddings=True,
            show_progress_bar=True,
        ).astype(np.float32)

        index = faiss.IndexFlatIP(vectors.shape[1])  # vector chuẩn hoá -> inner product = cosine
        index.add(vectors)

        out_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(index, str(out_dir / "index.faiss"))
        records = [{"chunk_id": c.chunk_id, "text": c.text, "metadata": c.metadata} for c in chunks]
        (out_dir / "metadata.json").write_text(
            json.dumps({"embedding_model": self.model_name, "records": records}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )


def write_chunks_jsonl(chunks: list[Chunk], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps({"chunk_id": c.chunk_id, "text": c.text, "metadata": c.metadata}, ensure_ascii=False))
            f.write("\n")

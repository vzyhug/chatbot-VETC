"""Pipeline offline: data/raw -> chunks.jsonl + FAISS index.

Chạy:  python ingestion_pipeline.py            (build đầy đủ)
       python ingestion_pipeline.py --no-index (chỉ chunk, không embedding)
"""

import argparse
import sys

from configs import settings
from src.ingestion.document_loader import load_documents
from src.ingestion.metadata import build_catalog_chunk, enrich_metadata
from src.ingestion.section_chunker import chunk_document
from src.ingestion.indexer import write_chunks_jsonl

EXPECTED_SECTIONS = 8


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-index", action="store_true", help="Chỉ tạo chunks.jsonl, bỏ qua embedding")
    args = parser.parse_args()

    docs = load_documents(settings.DATA_RAW_DIR)
    print(f"Đã đọc {len(docs)} tài liệu từ {settings.DATA_RAW_DIR}")

    chunks = []
    for doc in docs:
        doc_chunks = [enrich_metadata(c) for c in chunk_document(doc)]
        if len(doc_chunks) != EXPECTED_SECTIONS:
            print(f"  [CẢNH BÁO] {doc.source_id}: {len(doc_chunks)} mục (kỳ vọng {EXPECTED_SECTIONS})")
        chunks.extend(doc_chunks)

    chunks.append(build_catalog_chunk(chunks))
    write_chunks_jsonl(chunks, settings.CHUNKS_PATH)
    print(f"Đã ghi {len(chunks)} chunk -> {settings.CHUNKS_PATH}")

    if not args.no_index:
        from src.ingestion.indexer import VectorIndexer

        VectorIndexer(settings.EMBEDDING_MODEL).build(chunks, settings.VECTOR_INDEX_DIR)
        print(f"Đã build FAISS index -> {settings.VECTOR_INDEX_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

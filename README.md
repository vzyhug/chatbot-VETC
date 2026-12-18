# chatbot-VETC

Chatbot RAG tư vấn tuyển sinh cao đẳng chính quy 2027 của Trường Cao đẳng Công nghệ TP.HCM (HCT). Dữ liệu là 22 hồ sơ ngành trong `data/raw/`.

## Chạy nhanh

```bash
pip install -r requirements.txt
cp .env.example .env              # điền GEMINI_API_KEY (hoặc chọn LLM_PROVIDER khác)
python ingestion_pipeline.py      # build chunks + FAISS index (cần chạy lại khi data/raw thay đổi)
streamlit run streamlit_app.py
```

Kiểm thử: `python -m pytest`

## Cấu trúc

```text
configs/settings.py        Cấu hình (đọc từ .env)
data/raw/                  22 hồ sơ ngành (PDF)
data/processed/            chunks.jsonl + vector_index/ (sinh ra bởi ingestion_pipeline.py)
src/ingestion/             Đọc PDF → chia chunk theo mục → metadata → embedding/FAISS
src/rag/                   QueryAnalyzer, Retriever, guardrails, RAGPipeline (dùng chung)
src/llm/                   Prompt và LLM client (Gemini / OpenAI / local)
src/feedback/              Ghi log lượt chat + feedback
streamlit_app.py           Giao diện chat
ingestion_pipeline.py      Pipeline offline
tests/                     Test chunker và QueryAnalyzer
docs/architecture.md       Kiến trúc chi tiết
```

Chi tiết kiến trúc: [docs/architecture.md](docs/architecture.md)

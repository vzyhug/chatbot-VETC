# Kiến trúc RAG – DVC-BCA-RAG (Trợ lý ảo Công an xã An Viễn)

Tài liệu này tổng hợp kiến trúc Retrieval-Augmented Generation (RAG) **đang chạy thực tế trong code**. Hệ thống trả lời câu hỏi của người dân về thủ tục hành chính, cư trú, đăng ký xe, PCCC và an ninh trật tự. Câu trả lời chỉ dựa trên kho văn bản pháp luật và tài liệu nội bộ đã nạp vào.

---

## 1. Tổng quan

Hệ thống gồm 3 khối chính:

1. **Offline – Ingestion & Indexing:** đọc tài liệu thô → chia chunk → gắn metadata → embedding → FAISS index.
2. **Online – Query & Generation:** câu hỏi → guardrail khẩn cấp → retrieval → grader/reasoning → prompt → LLM (streaming).
3. **Feedback loop – Data review:** ghi log từng lượt chat vào Firebase → admin review → tạo yêu cầu cập nhật dữ liệu và GitHub Issue → dev rebuild index → deploy.

```text
                 ┌──────────────────── OFFLINE (ingestion_pipeline.py) ────────────────────┐
 data/raw/       │ document_loaders → custom_chunker → metadata_extractor → VectorIndexer  │
 (PDF/DOCX/TXT) ─┼─────────────────────────────────────────────────────────────────────────┼─► data/processed/
                 │        (pdfplumber/pypdf/docx2txt)   (multilingual-e5-small + FAISS IP) │     chunks.jsonl
                 └─────────────────────────────────────────────────────────────────────────┘     vector_index/{index.faiss, metadata.json}
                                                                                                        │
                 ┌──────────────────── ONLINE (streamlit_app.py / src/api/endpoint.py) ──────────────┐   │
 User question ─►│ 1. Emergency guardrail ──(khẩn cấp)──► Trả số 113/114/115, không gọi LLM          │   │
                 │ 2. ContextRetriever: QueryAnalyzer + Retriever (FAISS top-K, ngưỡng) + Grader ◄───┼───┘
                 │      └─(không có context)──► "Dữ liệu hiện tại không đủ..."                       │
                 │ 3. ReasoningChain (kiểm tra thiếu thông tin → câu hỏi làm rõ)                     │
                 │ 4. build_prompt(context, query) + lịch sử chat → LLM (Gemini/OpenAI) stream        │
                 └───────────────────────────────┬───────────────────────────────────────────────────┘
                                                 ▼
                 ┌──────────────────── FEEDBACK LOOP (src/training_data) ────────────────────┐
                 │ collect_chat_log → Firestore `chat_logs` → 👍/👎/sai thông tin              │
                 │ Trang "Dữ liệu review" → `data_update_requests` + GitHub Issue/Project      │
                 │ → Dev sửa tài liệu/chunker → rebuild index → validate → deploy              │
                 └───────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Công nghệ sử dụng

| Thành phần | Công nghệ | Vị trí |
|---|---|---|
| Giao diện chính | Streamlit (chat + trang review dữ liệu) | `streamlit_app.py` |
| API thay thế | FastAPI + SSE streaming, UI tĩnh HTML/JS | `src/api/endpoint.py`, `static/`, `main.py`, `app.py` |
| Đọc tài liệu | `pdfplumber` (ưu tiên), fallback `pypdf`; `docx2txt` | `src/ingestion/document_loaders.py` |
| Embedding | `sentence-transformers`, mặc định `intfloat/multilingual-e5-small` | `src/ingestion/indexer.py`, `src/rag_flow/retriever.py` |
| Vector store | FAISS `IndexFlatIP` (vector đã chuẩn hoá nên inner product = cosine) | `data/processed/vector_index/` |
| LLM | Client `AsyncOpenAI`: Gemini qua endpoint OpenAI-compatible (mặc định), OpenAI hoặc local | `src/llm/model_factory.py` |
| Lưu log và feedback | Firebase Firestore | `src/training_data/firebase_store.py` |
| Báo cáo cho dev | GitHub Issues + GitHub Projects (GraphQL) | `src/training_data/github_issues.py` |
| Cấu hình | `.env` / Streamlit secrets → `configs/settings.py` | `configs/settings.py` |

---

## 3. Pipeline Ingestion (offline)

Chạy bằng lệnh `python ingestion_pipeline.py`.

### 3.1. Load tài liệu – `document_loaders.py`
- Duyệt đệ quy `DATA_RAW_DIR` (mặc định `data/raw`, gồm `CRAWL-KNOWLEDGE-BASE/SRC-*` và `new_task/`).
- Hỗ trợ `.pdf`, `.docx`, `.txt`. **File `.doc` (Word cũ) hiện bị bỏ qua.** Một số văn bản luật và nghị định trong `SRC-F` đang ở dạng `.doc` nên chưa được nạp.
- PDF: đọc bằng `pdfplumber` trước. Nếu không lấy được chữ nào thì chuyển sang `pypdf`. Chưa có OCR nên PDF scan có thể ra rỗng và bị loại.
- Mỗi tài liệu có dạng `{source_id, file_path, relative_path, content}`.

### 3.2. Chunking – `custom_chunker.py`
Chunker tự viết, có nhận biết cấu trúc văn bản pháp luật:
- Tách theo đoạn (xuống dòng) rồi gộp các đoạn cho đến khi gần đủ `CHUNK_SIZE` (mặc định **2500 ký tự**).
- **Ngắt chunk khi gặp "Điều N"** nếu chunk hiện tại đã đầy hơn 50%, để giữ ranh giới điều luật.
- Đoạn nào dài hơn `CHUNK_SIZE` thì tách tiếp theo câu.
- Lưu ý: tham số `CHUNK_OVERLAP` (400) được khai báo nhưng **chưa được dùng**, nên các chunk hiện không chồng lấn nhau.

### 3.3. Metadata – `metadata_extractor.py`
Mỗi chunk có metadata được rút ra bằng regex và từ khoá:
- `filename`, `source_group` (ví dụ `SRC-F`, `new_task`)
- `document_number` (số hiệu văn bản, ví dụ `56/2024/NĐ-CP`)
- `doc_type`: Luật / Nghị định / Thông tư / Quyết định / Tiêu chuẩn-Quy chuẩn / Khác
- `category`: PCCC / Cư trú / Giao thông / An ninh trật tự / Thông tin địa phương / Chung

Metadata được tính trên **toàn bộ nội dung tài liệu**, nên mọi chunk của cùng một file có metadata giống nhau.

### 3.4. Embedding & Index – `indexer.py`
- Với model E5, thêm tiền tố `passage: ` vào chunk (query dùng `query: `).
- `normalize_embeddings=True` → `faiss.IndexFlatIP` (tìm kiếm chính xác, brute-force).
- Kết quả đầu ra:
  - `data/processed/chunks.jsonl`: hiện có khoảng **1.839 chunk**
  - `data/processed/vector_index/index.faiss` và `metadata.json` (text + metadata, ánh xạ 1-1 theo thứ tự vector)
- Script phụ `data/processed/clean_chunks.py`: làm sạch boilerplate như "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "CÔNG BÁO", số trang...

---

## 4. Luồng truy vấn (online)

Luồng này được cài ở 2 nơi gần như giống hệt nhau: `streamlit_app.py` (đang deploy) và `src/api/endpoint.py` (FastAPI + SSE).

### Bước 1 – Guardrail khẩn cấp (rule-based)
- Nếu câu hỏi chứa từ khoá khẩn cấp (`cháy`, `nổ`, `đánh nhau`, `cấp cứu`, `tai nạn`, `trộm cắp`, `cướp`...) **và không** chứa từ khoá hỏi thông tin (`quy định`, `thủ tục`, `pccc`, `mức phạt`, `là gì`...), hệ thống trả ngay số trực ban và 113 / 114 / 115.
- Nhánh này **không gọi LLM**, nên không có độ trễ và không có rủi ro bịa thông tin.

### Bước 2 – Retrieval: `ContextRetriever`
- `QueryAnalyzer.extract_entities`: lấy mã hồ sơ, số điện thoại, địa chỉ bằng regex.
- `Retriever.retrieve`: encode `query: <câu hỏi>` → FAISS search **top-K = 10** → giữ các chunk có cosine **≥ `SIMILARITY_THRESHOLD` (0.70)**.
- `Grader.is_sufficient`: heuristic, coi là đủ nếu có chunk score > 0.5 hoặc câu hỏi ngắn (< 5 từ). Kết quả chỉ là nhãn `status`; luồng chính dựa vào việc danh sách `contexts` có rỗng hay không.
- **Guardrail chống bịa:** nếu không còn chunk nào vượt ngưỡng, bot trả "Xin lỗi, dữ liệu hiện tại không đủ cung cấp câu trả lời cho bạn."

### Bước 3 – Reasoning: `ReasoningChain`
- Mục đích thiết kế: dựa vào `intent_code`, `required_entities` và `clarifying_question` của chunk để hỏi lại người dùng khi thiếu thông tin.
- **Hiện trạng:** chunk được tạo ra chưa có các trường này, `intent_code` luôn là `None`, và `QueryAnalyzer.classify_intent` chỉ là hàm rỗng.

### Bước 4 – Generation
- Ghép các chunk bằng `\n---\n` (Streamlit còn xoá chuỗi `...` dài), đưa vào `SYSTEM_PROMPT` qua `build_prompt(context, query)`.
- System prompt (`src/llm/prompt_templates.py`) đặt các quy tắc:
  - Đóng vai trợ lý của Công an xã.
  - **Không tóm tắt, liệt kê đủ 100%** nội dung có trong ngữ cảnh.
  - Trình bày bằng Markdown theo mẫu: Đối tượng áp dụng / Thành phần hồ sơ / Trình tự các bước / Thời hạn & Lệ phí.
  - Giữ nguyên trích dẫn Điều, Nghị định, Thông tư.
  - Không đẩy người dân ra trụ sở nếu ngữ cảnh đã có câu trả lời.
  - Nếu không có dữ liệu thì xin lỗi.
- Gọi `chat.completions.create(stream=True, temperature=0.3, max_tokens=2048)`.
  - Streamlit gửi kèm **toàn bộ lịch sử hội thoại** của phiên trước prompt hiện tại.
  - FastAPI chỉ gửi prompt hiện tại.
- Câu trả lời được stream dần lên UI. Có fallback khi LLM trả về rỗng hoặc gặp lỗi.

### Các loại phản hồi (`response_type`)
`emergency` · `no_data` · `clarification` · `normal` · `error`. Mỗi loại đều được ghi log.

---

## 5. Feedback loop & quản trị dữ liệu

```text
Lượt chat ─► collect_chat_log() ─► Firestore `chat_logs`
              (query, answer, contexts + score, entities, model, provider,
               session_id, turn_id, review_status="raw")
User bấm Helpful / Not helpful / Incorrect ─► update_chat_feedback(turn_id)
Admin (trang "Dữ liệu review" trong Streamlit):
   lọc / tìm kiếm log → đổi review_status → nhập câu trả lời đúng + lý do
   └─► create_data_update_request() → Firestore `data_update_requests`
   └─► create_github_issue() → GitHub Issue (+ thêm vào GitHub Project nếu bật)
Dev: sửa tài liệu trong data/raw hoặc sửa chunker
   → python ingestion_pipeline.py
   → scripts/validate_chunk_release.py (kiểm tra chunks + index trước khi deploy)
   → PR / push → Streamlit redeploy → bot dùng index mới
```

- `src/training_data/anonymizer.py`: ẩn PII (email, SĐT Việt Nam, số CCCD, mã hồ sơ) trước khi export.
- `scripts/export_chunk_review_dataset.py`: export log đã review để phân tích chunk và re-index.
- `scripts/export_preference_dataset.py`: export các câu trả lời đã được sửa thành bộ dữ liệu preference (phục vụ fine-tune hoặc DPO về sau).
- Quy trình chi tiết: `docs/chunk_release_workflow.md`.

---

## 6. Cấu hình chính (`configs/settings.py`)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | `gemini` / `openai` / `local` |
| `GEMINI_MODEL` / `OPENAI_MODEL` | `gemini-3.5-pro` / `gpt-4o` | Model sinh câu trả lời |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | Model embedding |
| `TOP_K` | 10 | Số chunk lấy từ FAISS |
| `SIMILARITY_THRESHOLD` | 0.70 | Ngưỡng cosine để giữ chunk |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | 2500 / 400 | Kích thước chunk (overlap chưa được áp dụng) |
| `ENABLE_FIREBASE_LOGGING` | false | Bật ghi log vào Firestore |
| `FIREBASE_COLLECTION` | `chat_logs` | Collection lưu log |

---

## 7. Triển khai

- **Streamlit Cloud / Hugging Face Spaces:** chạy `streamlit run streamlit_app.py`. Secrets được nạp vào biến môi trường bởi `_load_streamlit_secrets_into_env`. Index đã build sẵn được commit trong `data/processed`. Xem thêm `docs/streamlit_deploy.md`.
- **FastAPI:** `main.py` (port 8000) hoặc `app.py` (HF Spaces, port 7860). `Dockerfile` và `docker-compose.yaml` dùng cho bản API.
- Các thành phần RAG (model embedding, FAISS, LLM client) được cache bằng `@st.cache_resource`, nên chỉ load một lần cho mỗi tiến trình.

---

## 8. Hạn chế hiện tại & hướng cải thiện

| # | Hạn chế | Gợi ý |
|---|---|---|
| 1 | Bỏ qua file `.doc`; PDF scan không có OCR | Chuyển `.doc` sang `.docx` (LibreOffice) và thêm OCR (Tesseract hoặc PaddleOCR) |
| 2 | `CHUNK_OVERLAP` chưa được dùng | Cài overlap, hoặc chunk theo cấu trúc Chương / Điều / Khoản |
| 3 | Metadata gán theo cả file, nhiều nhãn chưa chính xác (ví dụ chữ "luật" xuất hiện ở mọi nơi) | Trích metadata theo từng chunk và dùng metadata để lọc khi retrieve |
| 4 | Chỉ có dense retrieval, chưa có rerank | Hybrid BM25 + dense, thêm cross-encoder reranker |
| 5 | Ngưỡng 0.70 cố định, `Grader` chỉ là heuristic | Hiệu chỉnh ngưỡng trên tập đánh giá; dùng LLM-grader |
| 6 | `ReasoningChain` và intent chưa hoạt động | Gắn `intent_code` và `required_entities` cho chunk thủ tục, hoặc phân loại intent bằng LLM |
| 7 | Câu hỏi nối tiếp chưa được viết lại trước khi retrieve, lịch sử chat không giới hạn độ dài | Viết lại câu hỏi dựa trên lịch sử (query rewriting) và cắt bớt lịch sử theo số token |
| 8 | UI chưa hiện nguồn trích dẫn thật (chỉ có placeholder) | Hiển thị `filename`, `document_number` và score của từng chunk |
| 9 | Logic chat bị lặp giữa Streamlit và FastAPI | Tách thành một service `rag_flow.pipeline` dùng chung |
| 10 | `GovSearchTool` chỉ là giả lập | Tích hợp API hoặc scrape Cổng DVC làm fallback khi không có dữ liệu |

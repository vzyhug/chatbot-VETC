# Kiến trúc RAG – Chatbot tư vấn tuyển sinh HCT

Chatbot trả lời học sinh và phụ huynh về tuyển sinh **cao đẳng chính quy 2027** của Trường Cao đẳng Công nghệ TP.HCM (HCT, mã trường C93). Câu trả lời chỉ dựa trên 22 hồ sơ ngành trong `data/raw/`.

Kiến trúc tham khảo từ dự án DVC-BCA-RAG (trợ lý dịch vụ công). Phần nội dung, cách chunk, guardrail và prompt được thiết kế lại cho bài toán tuyển sinh.

---

## 1. Tổng quan

```text
                 ┌──────────────── OFFLINE (ingestion_pipeline.py) ─────────────────┐
 data/raw/       │ document_loader → section_chunker → metadata → VectorIndexer     │
 22 hồ sơ ngành ─┼──────────────────────────────────────────────────────────────────┼─► data/processed/
 (PDF)           │  (pypdf/pdfplumber)  (1 mục = 1 chunk)  (multilingual-e5-small    │     chunks.jsonl (177)
                 │                      + chunk tổng quan    + FAISS IndexFlatIP)    │     vector_index/
                 └──────────────────────────────────────────────────────────────────┘          │
                 ┌──────────────── ONLINE (src/rag/pipeline.py, dùng chung) ─────────┐          │
 Câu hỏi ───────►│ 1. Guardrail chào hỏi ──► trả lời cố định, không gọi LLM          │          │
                 │ 2. QueryAnalyzer: nhận diện ngành + chủ đề + câu hỏi nối tiếp     │          │
                 │ 3. Retriever: FAISS + lọc theo ngành / boost theo chủ đề ◄────────┼──────────┘
                 │      └─(không có chunk)──► "chưa có dữ liệu" + hotline tuyển sinh │
                 │ 4. build_messages(ngữ cảnh, lịch sử đã cắt) → LLM stream          │
                 └──────────────────────────────┬────────────────────────────────────┘
                                                ▼
                 server.py (FastAPI, NDJSON stream) → web/: widget chat hiển thị câu trả lời + nguồn + nút 👍/👎/⚠️
                 src/feedback/chat_logger.py → logs/chat_logs.jsonl
```

## 2. Kế thừa và thay đổi so với DVC-BCA-RAG

| Thành phần | DVC-BCA-RAG | Dự án này | Lý do |
|---|---|---|---|
| Chunking | Gộp đoạn tới 2500 ký tự, ngắt ở "Điều N" | **1 mục đánh số = 1 chunk** (8 mục × 22 ngành) + 1 chunk danh sách ngành | Hồ sơ ngành có cấu trúc cố định; mỗi chunk nói đúng một ngành, một chủ đề |
| Metadata | Gán theo cả file, dựa trên regex/từ khoá | **Theo từng chunk**: ngành, mục, chủ đề, mã ngành, chỉ tiêu, URL, cờ "chưa xác minh" | Khắc phục hạn chế #3 của dự án cũ |
| Retrieval | Dense top-K + ngưỡng cố định | Dense + **lọc theo ngành** được nhắc + boost theo chủ đề; ngưỡng chỉ áp khi không rõ ngành | Kho nhỏ (177 chunk), câu hỏi hầu như luôn gắn với một ngành |
| Hiểu câu hỏi | `classify_intent` rỗng | `QueryAnalyzer` luật: alias ngành (có/không dấu), chủ đề, câu nối tiếp | Không tốn LLM, dễ kiểm thử |
| Câu hỏi nối tiếp | Không xử lý | Dùng lại ngành của lượt trước ("ngành đó…") | Khắc phục hạn chế #7 |
| Guardrail | Khẩn cấp → 113/114/115 | Chào hỏi → câu giới thiệu; không đủ dữ liệu → hotline tuyển sinh | Đổi lĩnh vực |
| Logic chat | Lặp giữa Streamlit và FastAPI | **Một `RAGPipeline`** dùng chung cho mọi giao diện | Khắc phục hạn chế #9 |
| Nguồn trích dẫn | Placeholder | Hiển thị ngành + mục + điểm của từng chunk | Khắc phục hạn chế #8 |
| Lịch sử chat | Gửi toàn bộ | Cắt còn `MAX_HISTORY_TURNS` lượt | Khắc phục hạn chế #7 |
| Log/feedback | Firestore + GitHub Issue | File JSONL cục bộ (`logs/`) | Giai đoạn đầu; nâng lên Firestore khi deploy nhiều người dùng |
| LLM | `AsyncOpenAI` (Gemini/OpenAI/local) | `OpenAI` đồng bộ, cùng 3 provider | FastAPI chạy generator đồng bộ trong threadpool |

## 3. Dữ liệu nguồn

- 22 PDF `data/raw/NN_<slug>.pdf`, mỗi file 2 trang, thu thập từ website HCT ngày 16/12/2026.
- 8 mục cố định:
  1. Thông tin tuyển sinh
  2. Kiến thức và kỹ năng đào tạo
  3. Thực hành và phương pháp học
  4. Cơ hội nghề nghiệp
  5. Tư vấn lựa chọn và giới hạn dữ liệu
  6. Mục tiêu và chuẩn năng lực chuyên ngành (có 2 ngành ghi là "Nội dung chuyên ngành mở rộng")
  7. Chính sách và thông tin hỗ trợ tuyển sinh
  8. Nguồn dữ liệu chính thức
- Dữ liệu ghi rõ những gì **chưa xác minh**, ví dụ mã ngành của AI và Marketing, hay mức học phí. Prompt yêu cầu LLM giữ nguyên các lưu ý này và không tự bịa số liệu.

## 4. Pipeline ingestion (offline)

Chạy: `python ingestion_pipeline.py` (thêm `--no-index` nếu chỉ muốn chunk).

| Bước | File | Ghi chú |
|---|---|---|
| Đọc PDF | `src/ingestion/document_loader.py` | Dùng `pdfplumber` nếu đã cài, nếu không thì dùng `pypdf` |
| Chia chunk | `src/ingestion/section_chunker.py` | Bỏ dòng chân trang "HCT • Hồ sơ ngành NN …" và số trang; nối các dòng bị ngắt; thêm tiền tố `Ngành <tên> – <mục>` vào mỗi chunk |
| Metadata | `src/ingestion/metadata.py` | `topic`, `urls`, `has_caveat`, `program_code`, `quota_2027`; tạo chunk `catalog#all` |
| Index | `src/ingestion/indexer.py` | Tiền tố E5 `passage: ` / `query: `, chuẩn hoá vector, FAISS `IndexFlatIP`; `metadata.json` lưu tên model để retriever kiểm tra khớp |

Pipeline cảnh báo nếu một hồ sơ không ra đủ 8 mục, tức là PDF mới có định dạng khác.

## 5. Luồng truy vấn (online)

1. **Guardrail chào hỏi**: "xin chào", "cảm ơn"… thì trả câu giới thiệu, không gọi LLM.
2. **QueryAnalyzer** (`src/rag/query_analyzer.py`):
   - So khớp trên chuỗi đã bỏ dấu và khớp alias dài trước, để "điện công nghiệp" không bị nhận thành "điện tử".
   - "AI" và "IT" chỉ được nhận khi viết hoa, vì sau khi bỏ dấu chúng trùng với "ai" (người nào) và "ít".
   - Câu nối tiếp ("ngành đó", "ngành này"…) không nhắc tên ngành thì dùng lại ngành của lượt trước.
3. **Retriever** (`src/rag/retriever.py`):
   - Có ngành: chỉ lấy chunk của ngành đó (chia đều khi nhắc nhiều ngành), sắp theo cosine + boost chủ đề, không áp ngưỡng.
   - Không có ngành: lấy trên toàn kho, giữ các chunk có điểm ≥ `SIMILARITY_THRESHOLD`.
   - Nếu không còn chunk nào thì trả câu "chưa có dữ liệu" kèm hotline.
4. **Generation** (`src/llm/prompts.py`, `src/llm/client.py`): system prompt đóng vai tư vấn viên, chỉ dùng ngữ cảnh, giữ các lưu ý "chưa xác minh", phân biệt hệ cao đẳng và trung học nghề, có dòng "Nguồn:". Câu trả lời được stream; nếu LLM lỗi hoặc trả rỗng thì dùng câu dự phòng.

`response_type`: `greeting` · `no_data` · `normal` · `error`.

### Hiệu chỉnh ngưỡng (multilingual-e5-small, 18/12/2026)

| Câu hỏi | Điểm cao nhất |
|---|---|
| Đúng phạm vi, không nhắc ngành, không có từ khoá chủ đề ("học xong làm lập trình viên được không") | 0.863 |
| Ngoài phạm vi ("thời tiết", "giá vàng", "cách nấu phở") | ≤ 0.834 |

→ Chọn `SIMILARITY_THRESHOLD = 0.85`. Khi đổi model embedding, cần build lại index và hiệu chỉnh lại ngưỡng này.

## 6. Cấu hình (`configs/settings.py`, ghi đè bằng `.env`)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | `gemini` / `openai` / `local` |
| `GEMINI_MODEL` / `OPENAI_MODEL` / `LOCAL_MODEL` | `gemini-3.5-pro` / `gpt-4o` / `qwen2.5:7b` | Model sinh câu trả lời |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | Đổi model thì phải build lại index |
| `TOP_K` | 6 | Số chunk tối đa đưa vào prompt |
| `SIMILARITY_THRESHOLD` | 0.85 | Chỉ áp khi câu hỏi không nhắc ngành |
| `MAX_HISTORY_TURNS` | 6 | Số lượt hội thoại gần nhất gửi kèm |
| `ENABLE_CHAT_LOGGING` | true | Ghi `logs/chat_logs.jsonl` |
| `ADMISSION_HOTLINE` | 0903 373 447 | Dùng trong câu "chưa có dữ liệu" |

## 7. Chạy và kiểm thử

```bash
pip install -r requirements.txt
cp .env.example .env              # điền GEMINI_API_KEY
python ingestion_pipeline.py      # build lại khi data/raw thay đổi
python server.py                  # mở http://localhost:8000
python -m pytest                  # test chunker + QueryAnalyzer (không cần API key)
python -m pytest tests/test_query_analyzer.py -k ai   # chạy một test
```

Index đã build (`data/processed/`) được commit vào repo để có thể deploy mà không phải build lại.

## 8. Hạn chế và hướng phát triển

| # | Hạn chế | Gợi ý |
|---|---|---|
| 1 | Alias ngành và từ khoá chủ đề viết tay | Bổ sung từ log thực tế; hoặc phân loại bằng LLM khi luật không khớp |
| 2 | Chưa có dữ liệu học phí cụ thể và lịch nhận hồ sơ | Bổ sung tài liệu chung của trường (thông báo tuyển sinh, học phí) vào `data/raw/` |
| 3 | Chỉ có dense retrieval | Thêm BM25 (hybrid) nếu kho tài liệu lớn lên |
| 4 | Log lưu file cục bộ | Chuyển sang Firestore + trang review như DVC-BCA-RAG khi deploy |
| 5 | Một số URL bị ngắt dòng trong PDF và có thể bị dính chữ khi trích xuất (ví dụ `...chinh-quynam-2026`) | Mở thử các link; nếu sai thì sửa trong dữ liệu nguồn |
| 6 | Chưa có API | Thêm FastAPI gọi cùng `RAGPipeline` (không viết lại logic) |
| 7 | Chưa có bộ đánh giá | Tạo tập câu hỏi–đáp án mẫu để đo retrieval và chất lượng câu trả lời |

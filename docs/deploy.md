# Deploy bản demo

## Render.com (miễn phí, link cố định)

Bản deploy không cài torch. Câu hỏi được mã hoá bằng bản ONNX int8 của `multilingual-e5-small`
(`EMBEDDING_BACKEND=onnx`, xem `src/rag/embedder.py`). Server dùng khoảng 300 MB RAM, cao nhất
khoảng 390 MB, nên vừa gói free 512 MB. Kết quả truy xuất gần như trùng với bản torch (69/72 chunk).

Các file liên quan: `Dockerfile`, `requirements-deploy.txt`, `render.yaml`.

1. Push code lên GitHub (repo `origin`).
2. Đăng nhập https://dashboard.render.com bằng GitHub.
3. **New + → Blueprint** → chọn repo `chatbot-VETC` → Render đọc `render.yaml`.
4. Khi được hỏi, điền `GEMINI_API_KEY` (lưu trong Render, không nằm trong code).
5. Bấm **Apply**, đợi build xong (~5 phút). Link dạng `https://chatbot-hct.onrender.com`.

Không dùng Blueprint thì: **New + → Web Service** → chọn repo → Runtime **Docker**,
Instance type **Free**, Health check path `/api/health`, thêm biến môi trường `GEMINI_API_KEY`.

Ghi chú:
- Gói free tự ngủ sau 15 phút không có ai truy cập; lần mở tiếp theo mất khoảng 1 phút để khởi động lại.
- Log chat tắt (`ENABLE_CHAT_LOGGING=false`) vì ổ đĩa của Render bị xoá mỗi lần deploy hay restart.
- Mỗi IP được hỏi tối đa `RATE_LIMIT_PER_MIN` câu/phút (mặc định 10) để tránh hết quota Gemini.
- Mỗi lần push lên nhánh `main`, Render tự deploy lại.
- Thay đổi `data/raw` thì chạy `python ingestion_pipeline.py` ở máy local (cần `requirements.txt` đầy đủ),
  commit `data/processed` rồi push.

## Chia sẻ nhanh từ máy của bạn (link tạm thời)

Chạy server như bình thường (`python server.py`), rồi mở tunnel ở terminal khác:

```bash
winget install Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8000
```

Lệnh in ra link dạng `https://xxxx.trycloudflare.com`. Link chỉ sống khi máy bạn đang bật server và tunnel.

## Chạy bằng Docker ở bất kỳ đâu

```bash
docker build -t chatbot-hct .
docker run -p 10000:10000 -e GEMINI_API_KEY=... chatbot-hct
```

# Deploy bản demo

## Cách 1: Hugging Face Spaces (miễn phí, có link cố định)

Space miễn phí có 2 vCPU và 16 GB RAM, đủ để chạy embedding `multilingual-e5-small` + FAISS.

1. Vào https://huggingface.co/new-space
   - **Space name**: ví dụ `chatbot-hct`
   - **SDK**: Docker → Blank
   - **Hardware**: CPU basic (free), **Public**
2. Trong Space: **Settings → Variables and secrets → New secret**
   - `GEMINI_API_KEY` = key Gemini (bắt buộc, *không* để trong code)
   - (tuỳ chọn) Variables: `GEMINI_MODEL=gemini-3.5-flash-lite`, `RATE_LIMIT_PER_MIN=10`
3. Đẩy code lên Space (cần access token quyền *write*: https://huggingface.co/settings/tokens):

   ```bash
   git remote add space https://huggingface.co/spaces/<username>/chatbot-hct
   git push space main
   ```

   Khi Git hỏi mật khẩu, dán access token.

   `README.md` đã có sẵn header YAML mà Space cần (sdk: docker, app_port: 7860):

   ```yaml
   ---
   title: Chatbot tuyển sinh HCT
   emoji: 🎓
   colorFrom: blue
   colorTo: yellow
   sdk: docker
   app_port: 7860
   pinned: false
   ---
   ```

4. Đợi build (~5–10 phút lần đầu). Link dùng thử: `https://<username>-chatbot-hct.hf.space`

Ghi chú:
- Space free tự ngủ sau khoảng 48 giờ không ai truy cập; lần mở tiếp theo sẽ mất ~1 phút để khởi động lại.
- `ENABLE_CHAT_LOGGING=false` trong Dockerfile vì ổ đĩa của Space bị xoá khi restart. Muốn giữ log thì cần lưu ra dịch vụ ngoài.
- Thay đổi `data/raw` thì phải chạy `python ingestion_pipeline.py` ở máy local, commit `data/processed` rồi push lại.

## Cách 2: Chia sẻ nhanh từ máy của bạn (vài phút, link tạm thời)

Chạy server như bình thường (`python server.py`), rồi mở tunnel ở terminal khác:

```bash
# Cloudflare (không cần tài khoản): winget install Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8000
```

Lệnh in ra link dạng `https://xxxx.trycloudflare.com` để gửi cho người khác. Link chỉ sống khi máy bạn đang bật server và tunnel.

## Chạy bằng Docker ở bất kỳ đâu

```bash
docker build -t chatbot-hct .
docker run -p 7860:7860 -e GEMINI_API_KEY=... chatbot-hct
```

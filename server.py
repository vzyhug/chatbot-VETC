"""Web server: trang chủ trường + widget chatbot tư vấn tuyển sinh.

Chạy: uvicorn server:app --reload --port 8000   (mở http://localhost:8000)

API
  POST /api/chat      body {session_id, message, history, last_program_nos}
                      -> NDJSON stream: {"type":"token","text":...} ... {"type":"done", ...}
  POST /api/feedback  body {turn_id, rating, comment}
  GET  /api/health
"""

import json
import os
import threading
import time
from collections import defaultdict, deque
from collections.abc import Iterator
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from configs import settings
from src.feedback.chat_logger import log_feedback, log_turn
from src.rag.pipeline import RAGPipeline

WEB_DIR = Path(__file__).resolve().parent / "web"



@lru_cache(maxsize=1)
def get_pipeline() -> RAGPipeline:
    return RAGPipeline()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    keys = {"gemini": settings.GEMINI_API_KEY, "openai": settings.OPENAI_API_KEY, "local": "local"}
    if not keys.get(settings.LLM_PROVIDER):
        print(f"[CẢNH BÁO] Chưa có API key cho LLM_PROVIDER={settings.LLM_PROVIDER}. "
              "Tạo file .env (copy từ .env.example) và điền key, nếu không bot sẽ chỉ trả lời 'gặp sự cố'.")
    # Tải embedding model + FAISS index ngay khi khởi động để lượt chat đầu không bị chậm.
    get_pipeline()
    yield


app = FastAPI(title="Tư vấn tuyển sinh HCT", lifespan=lifespan)


class HistoryItem(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    session_id: str = Field(..., max_length=64)
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[HistoryItem] = []
    last_program_nos: list[str] = []


class FeedbackRequest(BaseModel):
    turn_id: str
    rating: str = Field(..., pattern="^(helpful|not_helpful|incorrect)$")
    comment: str = ""


# Giới hạn số câu hỏi mỗi IP để bản demo public không bị spam hết quota API.
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "10"))
_hits: dict[str, deque] = defaultdict(deque)
_hits_lock = threading.Lock()


def _check_rate_limit(request: Request) -> None:
    if RATE_LIMIT_PER_MIN <= 0:
        return
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() or (request.client.host if request.client else "?")
    now = time.monotonic()
    with _hits_lock:
        q = _hits[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= RATE_LIMIT_PER_MIN:
            raise HTTPException(429, "Bạn hỏi hơi nhanh, vui lòng đợi khoảng 1 phút rồi hỏi tiếp.")
        q.append(now)


def _line(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False) + "\n"


@app.post("/api/chat")
def chat(req: ChatRequest, request: Request) -> StreamingResponse:
    _check_rate_limit(request)
    history = [h.model_dump() for h in req.history if h.role in ("user", "assistant")]
    result = get_pipeline().run(req.message.strip(), history, req.last_program_nos)

    def stream() -> Iterator[str]:
        parts: list[str] = []
        for token in result.answer_stream:
            parts.append(token)
            yield _line({"type": "token", "text": token})
        answer = "".join(parts)
        turn_id = log_turn(
            req.session_id, req.message, answer, result.response_type,
            result.contexts, result.program_nos, result.model,
        )
        sources = [
            {
                "program_name": c.metadata.get("program_name"),
                "section_title": c.metadata.get("section_title"),
                "score": round(float(c.score), 3),
            }
            for c in result.contexts
        ]
        yield _line({
            "type": "done",
            "turn_id": turn_id,
            "response_type": result.response_type,
            "program_nos": result.program_nos,
            "sources": sources,
        })

    return StreamingResponse(stream(), media_type="application/x-ndjson")


@app.post("/api/feedback")
def feedback(req: FeedbackRequest) -> dict:
    log_feedback(req.turn_id, req.rating, req.comment)
    return {"ok": True}


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


if __name__ == "__main__":
    import os

    import uvicorn

    # Local: http://127.0.0.1:8000 ; Docker/HF Spaces đặt HOST=0.0.0.0 PORT=7860
    uvicorn.run("server:app", host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))

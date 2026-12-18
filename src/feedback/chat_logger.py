"""Ghi log từng lượt chat và feedback ra file JSONL.

Đây là bản tối giản của feedback loop. Khi cần review tập trung (nhiều người dùng, deploy cloud),
thay phần ghi file bằng Firestore như dự án tham khảo.
"""

import json
import threading
import uuid
from datetime import datetime, timezone

from configs import settings

_lock = threading.Lock()


def _append(record: dict) -> None:
    if not settings.ENABLE_CHAT_LOGGING:
        return
    settings.CHAT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _lock, settings.CHAT_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def log_turn(session_id: str, query: str, answer: str, response_type: str, contexts, program_nos, model) -> str:
    turn_id = uuid.uuid4().hex
    _append(
        {
            "type": "turn",
            "turn_id": turn_id,
            "session_id": session_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "query": query,
            "answer": answer,
            "response_type": response_type,
            "program_nos": program_nos,
            "model": model,
            "contexts": [{"chunk_id": c.chunk_id, "score": round(c.score, 4)} for c in contexts],
            "review_status": "raw",
        }
    )
    return turn_id


def log_feedback(turn_id: str, rating: str, comment: str = "") -> None:
    """rating: helpful | not_helpful | incorrect"""
    _append(
        {
            "type": "feedback",
            "turn_id": turn_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "rating": rating,
            "comment": comment,
        }
    )

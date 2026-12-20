"""Cấu hình tập trung. Giá trị lấy từ biến môi trường / file .env."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _get(name: str, default: str) -> str:
    return os.getenv(name, default)


# --- Dữ liệu ---
DATA_RAW_DIR = ROOT_DIR / _get("DATA_RAW_DIR", "data/raw")
DATA_PROCESSED_DIR = ROOT_DIR / _get("DATA_PROCESSED_DIR", "data/processed")
CHUNKS_PATH = DATA_PROCESSED_DIR / "chunks.jsonl"
VECTOR_INDEX_DIR = DATA_PROCESSED_DIR / "vector_index"

# --- Embedding & retrieval ---
EMBEDDING_MODEL = _get("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
EMBEDDING_BACKEND = _get("EMBEDDING_BACKEND", "auto")  # auto | torch | onnx (onnx: không cần torch, nhẹ RAM)
TOP_K = int(_get("TOP_K", "6"))
SIMILARITY_THRESHOLD = float(_get("SIMILARITY_THRESHOLD", "0.85"))

# --- LLM (client OpenAI-compatible) ---
LLM_PROVIDER = _get("LLM_PROVIDER", "gemini")  # gemini | openai | local
GEMINI_API_KEY = _get("GEMINI_API_KEY", "")
GEMINI_MODEL = _get("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_BASE_URL = _get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
OPENAI_API_KEY = _get("OPENAI_API_KEY", "")
OPENAI_MODEL = _get("OPENAI_MODEL", "gpt-4o")
LOCAL_BASE_URL = _get("LOCAL_BASE_URL", "http://localhost:11434/v1")
LOCAL_MODEL = _get("LOCAL_MODEL", "qwen2.5:7b")
LLM_TEMPERATURE = float(_get("LLM_TEMPERATURE", "0.3"))
LLM_MAX_TOKENS = int(_get("LLM_MAX_TOKENS", "1536"))
MAX_HISTORY_TURNS = int(_get("MAX_HISTORY_TURNS", "6"))

# --- Log hội thoại ---
ENABLE_CHAT_LOGGING = _get("ENABLE_CHAT_LOGGING", "true").lower() == "true"
CHAT_LOG_PATH = ROOT_DIR / _get("CHAT_LOG_PATH", "logs/chat_logs.jsonl")

# --- Thông tin liên hệ dùng khi không đủ dữ liệu (lấy từ hồ sơ ngành) ---
ADMISSION_HOTLINE = _get("ADMISSION_HOTLINE", "0903 373 447")
ADMISSION_CONTACT_URL = _get("ADMISSION_CONTACT_URL", "https://tuyensinh.vetc.edu.vn/lien-he")

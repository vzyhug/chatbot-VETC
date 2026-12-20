# Image chạy web chatbot (dùng cho Hugging Face Spaces / mọi nơi chạy Docker).
# Index FAISS đã build sẵn trong data/processed nên không cần chạy ingestion trong image.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/.cache/huggingface \
    HOST=0.0.0.0 \
    PORT=7860 \
    ENABLE_CHAT_LOGGING=false

WORKDIR /app

# torch bản CPU để image nhẹ hơn nhiều so với bản CUDA mặc định
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY configs ./configs
COPY src ./src
COPY web ./web
COPY data/processed ./data/processed
COPY server.py .

# Tải sẵn model embedding lúc build để server khởi động nhanh
RUN python -c "from configs import settings; from sentence_transformers import SentenceTransformer; SentenceTransformer(settings.EMBEDDING_MODEL)"

# HF Spaces chạy container với user uid 1000
RUN useradd -m -u 1000 user && chown -R user /app
USER user

EXPOSE 7860
CMD ["python", "server.py"]

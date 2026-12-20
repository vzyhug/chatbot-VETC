# Image chạy web chatbot (Render / mọi nơi chạy Docker), vừa RAM 512 MB.
# - Không cài torch: câu hỏi mã hoá bằng bản ONNX int8 của multilingual-e5-small.
# - Index FAISS đã build sẵn trong data/processed nên không chạy ingestion trong image.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/.cache/huggingface \
    HOST=0.0.0.0 \
    PORT=10000 \
    EMBEDDING_BACKEND=onnx \
    ENABLE_CHAT_LOGGING=false \
    OMP_NUM_THREADS=1

WORKDIR /app

COPY requirements-deploy.txt .
RUN pip install -r requirements-deploy.txt

COPY configs ./configs
COPY src ./src
COPY web ./web
COPY data/processed ./data/processed
COPY server.py .

# Tải sẵn model ONNX + sentencepiece lúc build để server khởi động nhanh
RUN python -c "from configs import settings; from src.rag.embedder import OnnxEmbedder; OnnxEmbedder(settings.EMBEDDING_MODEL)"

RUN useradd -m -u 1000 user && chown -R user /app
USER user

EXPOSE 10000
CMD ["python", "server.py"]

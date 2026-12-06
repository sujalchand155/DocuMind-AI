FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/app/.cache/huggingface \
    TOKENIZERS_PARALLELISM=false

WORKDIR /app

# Install CPU-only PyTorch first to avoid pulling multi-GB CUDA wheels
RUN uv pip install --system --no-cache --index-url https://download.pytorch.org/whl/cpu torch

COPY pyproject.toml ./
RUN uv pip install --system --no-cache .

# Pre-cache HuggingFace embedding model weights for fast Render startup
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

COPY app ./app
RUN mkdir -p /app/data/chroma_db /app/data/uploads

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

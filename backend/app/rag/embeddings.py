"""Cached HuggingFace sentence-transformers embedding provider."""

from functools import lru_cache

from langchain_huggingface import HuggingFaceEmbeddings

from app.config import get_settings


@lru_cache(maxsize=4)
def get_embeddings(
    model_name: str | None = None,
    device: str | None = None,
) -> HuggingFaceEmbeddings:
    """Return a cached HuggingFaceEmbeddings instance for sentence-transformers."""
    settings = get_settings()
    resolved_model = model_name or settings.embedding_model_name
    resolved_device = device or settings.embedding_device

    return HuggingFaceEmbeddings(
        model_name=resolved_model,
        model_kwargs={"device": resolved_device},
        encode_kwargs={"normalize_embeddings": True},
    )

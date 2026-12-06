"""Unit tests for DocumentRetriever and GeminiLLMClient error/retry handling."""

from pathlib import Path
from unittest.mock import patch

from langchain_core.documents import Document
from langchain_core.messages import AIMessageChunk, HumanMessage
import pytest

from app.config import Settings
from app.rag.llm import (
    GeminiLLMClient,
    LLMConfigurationError,
    LLMRateLimitError,
    extract_text_from_chunk,
    validate_model_name,
)
from app.rag.retriever import DocumentRetriever, RetrieverConfig, build_chroma_where
from app.rag.vector_store import VectorStoreManager
from tests.test_vector_store import DeterministicFakeEmbeddings


class ReverseOrderReranker:
    """Test reranker hook verifying candidate reordering and truncation."""

    def rerank(
        self,
        query: str,
        candidates: list[tuple[Document, float]],
        top_k: int,
    ) -> list[tuple[Document, float]]:
        return list(reversed(candidates))[:top_k]


def test_build_chroma_where_handles_single_multiple_and_extra_filters() -> None:
    assert build_chroma_where() is None
    assert build_chroma_where(document_ids=["d1"]) == {"document_id": "d1"}
    assert build_chroma_where(document_ids=["d1", "d2"]) == {
        "document_id": {"$in": ["d1", "d2"]}
    }
    assert build_chroma_where(document_ids=["d1"], filters={"file_type": "pdf"}) == {
        "$and": [{"document_id": "d1"}, {"file_type": "pdf"}]
    }


def test_retriever_returns_sources_trace_and_supports_reranker(tmp_path: Path) -> None:
    store = VectorStoreManager(
        persist_directory=tmp_path / "chroma",
        collection_name="ret_test",
        embedding_function=DeterministicFakeEmbeddings(),
    )
    store.add_chunks(
        [
            Document(
                page_content="Alpha chunk about vector indexing.",
                metadata={
                    "document_id": "doc-1",
                    "chunk_id": "doc-1:0",
                    "chunk_index": 0,
                    "source_name": "alpha.pdf",
                    "file_type": "pdf",
                    "page_number": 2,
                },
            ),
            Document(
                page_content="Beta chunk about Gemini streaming.",
                metadata={
                    "document_id": "doc-2",
                    "chunk_id": "doc-2:0",
                    "chunk_index": 0,
                    "source_name": "beta.txt",
                    "file_type": "txt",
                    "page_number": 1,
                },
            ),
        ]
    )

    retriever = DocumentRetriever(store, reranker=ReverseOrderReranker())
    sources, docs, trace = retriever.retrieve(
        "vector indexing", config=RetrieverConfig(top_k=1)
    )

    assert len(sources) == 1
    assert len(docs) == 1
    assert trace.top_k == 1
    assert trace.retrieval_ms >= 0.0
    assert sources[0].source_index == 1


def test_llm_helpers_and_missing_key_guard(tmp_path: Path) -> None:
    assert extract_text_from_chunk(AIMessageChunk(content="hello")) == "hello"
    assert (
        extract_text_from_chunk(
            AIMessageChunk(content=[{"type": "text", "text": "part1"}, "part2"])
        )
        == "part1part2"
    )

    assert validate_model_name(None, "gemini-3.8-flash") == "gemini-3.8-flash"
    with pytest.raises(LLMConfigurationError, match="deprecated"):
        validate_model_name("gemini-2.5-pro", "gemini-3.8-flash")

    settings = Settings(
        _env_file=None,
        GOOGLE_API_KEY="",
        chroma_persist_dir=tmp_path / "chroma",
        upload_dir=tmp_path / "uploads",
        registry_path=tmp_path / "registry.json",
    )
    client = GeminiLLMClient(settings)
    with pytest.raises(LLMConfigurationError, match="GOOGLE_API_KEY"):
        client.build_model()


async def test_llm_astream_retries_and_raises_rate_limit(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        GOOGLE_API_KEY="test-key-not-real",
        chroma_persist_dir=tmp_path / "chroma",
        upload_dir=tmp_path / "uploads",
        registry_path=tmp_path / "registry.json",
    )
    client = GeminiLLMClient(settings)

    class FlakyModel:
        def __init__(self) -> None:
            self.calls = 0

        async def astream(self, messages):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            yield AIMessageChunk(content="Recovered ")
            yield AIMessageChunk(content="answer.")

    flaky = FlakyModel()
    with patch.object(client, "build_model", return_value=flaky):
        with patch("app.rag.llm.asyncio.sleep", return_value=None):
            chunks = [
                token
                async for token in client.astream_chat(
                    [HumanMessage(content="hi")], max_attempts=2
                )
            ]
    assert "".join(chunks) == "Recovered answer."
    assert flaky.calls == 2

    class AlwaysRateLimitedModel:
        async def astream(self, messages):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
            yield  # pragma: no cover

    with patch.object(client, "build_model", return_value=AlwaysRateLimitedModel()):
        with patch("app.rag.llm.asyncio.sleep", return_value=None):
            with pytest.raises(LLMRateLimitError):
                async for _ in client.astream_chat(
                    [HumanMessage(content="hi")], max_attempts=2
                ):
                    pass

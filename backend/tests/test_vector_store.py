"""Unit tests for ChromaDB VectorStoreManager and DocumentRegistry."""

from datetime import UTC, datetime
import hashlib
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.rag.vector_store import VectorStoreManager
from app.schemas import DocumentRecord
from app.storage.document_registry import DocumentRegistry


class DeterministicFakeEmbeddings(Embeddings):
    """Lightweight deterministic embeddings for offline unit testing."""

    dim: int = 32

    def _embed(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.lower().encode("utf-8")).digest()
        vec = [((b / 255.0) * 2.0 - 1.0) for b in digest[: self.dim]]
        norm = sum(x * x for x in vec) ** 0.5 or 1.0
        return [x / norm for x in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


def test_vector_store_add_search_filter_and_delete(tmp_path: Path) -> None:
    manager = VectorStoreManager(
        persist_directory=tmp_path / "chroma",
        collection_name="test_collection",
        embedding_function=DeterministicFakeEmbeddings(),
    )

    chunks = [
        Document(
            page_content="ChromaDB persists vector embeddings locally on disk.",
            metadata={
                "document_id": "doc-a",
                "chunk_id": "doc-a:0",
                "chunk_index": 0,
                "source_name": "chroma.txt",
                "page_number": 1,
            },
        ),
        Document(
            page_content="FastAPI serves streaming SSE endpoints for chat.",
            metadata={
                "document_id": "doc-b",
                "chunk_id": "doc-b:0",
                "chunk_index": 0,
                "source_name": "fastapi.txt",
                "page_number": 1,
            },
        ),
    ]

    added_ids = manager.add_chunks(chunks)
    assert added_ids == ["doc-a:0", "doc-b:0"]
    assert manager.get_chunk_count() == 2

    filtered = manager.similarity_search_with_scores(
        "streaming SSE", k=4, where={"document_id": "doc-b"}
    )
    assert len(filtered) == 1
    assert filtered[0][0].metadata["document_id"] == "doc-b"

    deleted = manager.delete_document("doc-a")
    assert deleted == 1
    assert manager.get_chunk_count() == 1
    assert manager.get_chunk_count("doc-a") == 0


def test_document_registry_crud_and_persistence(tmp_path: Path) -> None:
    registry_path = tmp_path / "registry.json"
    registry = DocumentRegistry(registry_path)

    record = DocumentRecord(
        document_id="doc-1",
        filename="architecture.pdf",
        file_type="pdf",
        file_size_bytes=2048,
        page_count=4,
        chunk_count=12,
        chunk_size=1000,
        chunk_overlap=200,
        uploaded_at=datetime.now(UTC),
        storage_path="data/uploads/doc-1_architecture.pdf",
    )
    registry.upsert_document(record)

    reloaded = DocumentRegistry(registry_path)
    docs = reloaded.list_documents()
    assert reloaded.count() == 1
    assert len(docs) == 1
    assert docs[0].document_id == "doc-1"
    assert docs[0].filename == "architecture.pdf"

    removed = reloaded.delete_document("doc-1")
    assert removed is not None
    assert reloaded.count() == 0

"""Unit tests for text splitting and metadata enrichment."""

from langchain_core.documents import Document
import pytest

from app.rag.text_splitter import TextSplitError, split_documents


def test_split_documents_preserves_metadata_and_assigns_chunk_ids() -> None:
    long_text = " ".join(f"Sentence {i} discusses RAG architecture and embeddings." for i in range(40))
    docs = [
        Document(
            page_content=long_text,
            metadata={
                "document_id": "doc-123",
                "source_name": "rag_guide.pdf",
                "file_type": "pdf",
                "page_number": 3,
            },
        )
    ]

    chunks = split_documents(docs, chunk_size=250, chunk_overlap=40)

    assert len(chunks) > 1
    for idx, chunk in enumerate(chunks):
        assert len(chunk.page_content) <= 250
        assert chunk.metadata["document_id"] == "doc-123"
        assert chunk.metadata["source_name"] == "rag_guide.pdf"
        assert chunk.metadata["page_number"] == 3
        assert chunk.metadata["chunk_index"] == idx
        assert chunk.metadata["chunk_id"] == f"doc-123:{idx}"


def test_split_documents_validates_chunk_params() -> None:
    doc = [Document(page_content="Short text.", metadata={"document_id": "d1"})]

    with pytest.raises(TextSplitError):
        split_documents(doc, chunk_size=50, chunk_overlap=10)

    with pytest.raises(TextSplitError):
        split_documents(doc, chunk_size=200, chunk_overlap=200)

    with pytest.raises(TextSplitError):
        split_documents(doc, chunk_size=200, chunk_overlap=-1)

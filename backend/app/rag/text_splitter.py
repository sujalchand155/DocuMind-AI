"""Configurable text chunking using RecursiveCharacterTextSplitter."""

from collections.abc import Sequence

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


class TextSplitError(ValueError):
    """Raised when chunking parameters are invalid."""


def split_documents(
    documents: Sequence[Document],
    *,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[Document]:
    """Split cleaned documents into overlapping chunks with deterministic metadata."""
    if chunk_size < 100:
        raise TextSplitError("chunk_size must be at least 100 characters.")
    if chunk_overlap < 0:
        raise TextSplitError("chunk_overlap cannot be negative.")
    if chunk_overlap >= chunk_size:
        raise TextSplitError("chunk_overlap must be strictly smaller than chunk_size.")
    if not documents:
        return []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        add_start_index=True,
    )

    chunks = splitter.split_documents(list(documents))
    enriched_chunks: list[Document] = []

    for chunk_index, chunk in enumerate(chunks):
        content = chunk.page_content.strip()
        if not content:
            continue

        meta = dict(chunk.metadata)
        document_id = str(meta.get("document_id", "unknown"))
        meta["chunk_index"] = chunk_index
        meta["chunk_id"] = f"{document_id}:{chunk_index}"
        enriched_chunks.append(Document(page_content=content, metadata=meta))

    return enriched_chunks

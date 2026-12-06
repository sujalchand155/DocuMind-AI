"""Persistent ChromaDB vector store management via langchain-chroma."""

from pathlib import Path
from typing import Any

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import VectorStoreRetriever


class VectorStoreManager:
    """Manages persistent ChromaDB storage, batch indexing, deletion, and search."""

    def __init__(
        self,
        *,
        persist_directory: Path,
        collection_name: str,
        embedding_function: Embeddings,
    ) -> None:
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self.embedding_function = embedding_function

        self._store = Chroma(
            collection_name=self.collection_name,
            embedding_function=self.embedding_function,
            persist_directory=str(self.persist_directory),
            collection_metadata={"hnsw:space": "cosine"},
        )

    @property
    def store(self) -> Chroma:
        """Expose underlying Chroma vector store for LangChain interoperability."""
        return self._store

    def add_chunks(self, chunks: list[Document], batch_size: int = 128) -> list[str]:
        """Embed and persist document chunks into ChromaDB with deterministic IDs."""
        if not chunks:
            return []

        ids: list[str] = []
        for offset in range(0, len(chunks), batch_size):
            batch = chunks[offset : offset + batch_size]
            batch_ids = [
                str(doc.metadata.get("chunk_id") or f"chunk:{offset + idx}")
                for idx, doc in enumerate(batch)
            ]
            self._store.add_documents(documents=batch, ids=batch_ids)
            ids.extend(batch_ids)
        return ids

    def delete_document(self, document_id: str) -> int:
        """Remove all chunks belonging to a document_id and return deleted count."""
        existing = self._store.get(where={"document_id": document_id}, include=[])
        existing_ids: list[str] = existing.get("ids") or []
        if not existing_ids:
            return 0
        self._store.delete(ids=existing_ids)
        return len(existing_ids)

    def get_chunk_count(self, document_id: str | None = None) -> int:
        """Return total stored chunks or chunk count for a specific document."""
        if document_id is None:
            return self._store._collection.count()
        existing = self._store.get(where={"document_id": document_id}, include=[])
        return len(existing.get("ids") or [])

    def similarity_search_with_scores(
        self,
        query: str,
        *,
        k: int = 4,
        where: dict[str, Any] | None = None,
    ) -> list[tuple[Document, float]]:
        """Run cosine semantic search returning (Document, relevance_score) pairs."""
        total = self.get_chunk_count()
        if total == 0:
            return []

        effective_k = min(max(k, 1), total)
        kwargs: dict[str, Any] = {"k": effective_k}
        if where:
            kwargs["filter"] = where

        raw_results = self._store.similarity_search_with_score(query, **kwargs)
        # Chroma cosine distance lies in [0, 2]; convert to bounded [0.0, 1.0] similarity
        return [
            (doc, max(0.0, min(1.0, 1.0 - float(dist))))
            for doc, dist in raw_results
        ]

    def get_documents(
        self,
        *,
        where: dict[str, Any] | None = None,
    ) -> list[Document]:
        """Fetch stored Document chunks (text + metadata) matching optional Chroma filter."""
        kwargs: dict[str, Any] = {"include": ["documents", "metadatas"]}
        if where:
            kwargs["where"] = where
        raw = self._store.get(**kwargs)
        texts = raw.get("documents") or []
        metadatas = raw.get("metadatas") or []
        docs: list[Document] = []
        for text, meta in zip(texts, metadatas):
            if text:
                docs.append(Document(page_content=text, metadata=dict(meta or {})))
        return docs

    def as_retriever(
        self,
        *,
        k: int = 4,
        where: dict[str, Any] | None = None,
    ) -> VectorStoreRetriever:
        """Create a LangChain VectorStoreRetriever for extensible chain composition."""
        search_kwargs: dict[str, Any] = {"k": k}
        if where:
            search_kwargs["filter"] = where
        return self._store.as_retriever(search_type="similarity", search_kwargs=search_kwargs)

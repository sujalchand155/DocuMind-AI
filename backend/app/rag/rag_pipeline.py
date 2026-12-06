"""End-to-end RAG orchestration pipeline for document ingestion and streaming grounded chat."""

import asyncio
from collections.abc import AsyncIterator
import hashlib
import json
from pathlib import Path
import time
from typing import Any, Protocol
import uuid
from datetime import UTC, datetime

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from app.config import Settings, get_settings
from app.rag.document_loader import load_document
from app.rag.embeddings import get_embeddings
from app.rag.evaluator import RetrievalEvaluator
from app.rag.llm import (
    GeminiLLMClient,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMServiceError,
    validate_model_name,
)
from app.rag.retriever import DocumentRetriever, RetrieverConfig
from app.rag.text_splitter import split_documents
from app.rag.vector_store import VectorStoreManager
from app.schemas import (
    ChatMessage,
    ChatRequest,
    DeleteDocumentResponse,
    DocumentChunksResponse,
    DocumentChunkView,
    DocumentInfo,
    DocumentRecord,
    DocumentUploadResponse,
    SourceChunk,
)
from app.storage.chat_history import ChatHistoryStore
from app.storage.document_registry import DocumentRegistry

_GROUNDED_SYSTEM_PROMPT = """You are DocuMind AI, an accurate and helpful document research assistant.
Answer the user's question using ONLY the retrieved document excerpts provided in the context below.

Rules:
1. Ground every factual claim in the provided excerpts and cite sources inline using [Source N] notation (e.g., [Source 1], [Source 2]).
2. If the provided context does not contain enough information to answer the question, state clearly what is missing instead of guessing or fabricating facts.
3. Structure your answer cleanly using Markdown (headings, bullet points, or code blocks where helpful).
4. Do not reveal or invent source metadata that is not present in the context."""


class QueryRewriter(Protocol):
    """Extension hook for conversational query rewriting or HyDE expansion."""

    async def rewrite(self, query: str, history: list[ChatMessage]) -> str:
        """Transform a user query prior to retrieval."""
        ...


class GeminiQueryRewriter:
    """Uses Gemini to condense follow-up questions with history into standalone search queries."""

    def __init__(self, llm_client: GeminiLLMClient) -> None:
        self.llm_client = llm_client

    async def rewrite(self, query: str, history: list[ChatMessage]) -> str:
        if not history:
            return query

        history_lines = "\n".join(
            f"{turn.role.upper()}: {turn.content[:400]}" for turn in history[-4:]
        )
        prompt = (
            "Rewrite the following user follow-up question into a concise, standalone "
            "search query using context from the conversation history. Return ONLY the "
            "rewritten query with no quotes or explanation.\n\n"
            f"History:\n{history_lines}\n\n"
            f"Follow-up question: {query}"
        )
        try:
            rewritten = await self.llm_client.agenerate(
                [HumanMessage(content=prompt)],
                temperature=0.0,
            )
            cleaned = rewritten.strip().strip('"').strip("'")
            return cleaned or query
        except Exception:
            return query


class DuplicateDocumentError(Exception):
    """Raised when uploading a file whose SHA-256 hash is already indexed."""

    def __init__(self, message: str, *, existing_document_id: str) -> None:
        super().__init__(message)
        self.existing_document_id = existing_document_id


def _compute_file_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as f:
        while block := f.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


class RAGPipeline:
    """Coordinates ingestion, ChromaDB persistence, retrieval, and Gemini streaming."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        registry: DocumentRegistry | None = None,
        chat_history: ChatHistoryStore | None = None,
        vector_store: VectorStoreManager | None = None,
        retriever: DocumentRetriever | None = None,
        llm_client: GeminiLLMClient | None = None,
        query_rewriter: QueryRewriter | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_directories()

        self.registry = registry or DocumentRegistry(self.settings.registry_file_path)
        self.chat_history = chat_history or ChatHistoryStore(
            self.settings.chat_history_file_path
        )
        if vector_store is None:
            embeddings = get_embeddings(
                self.settings.embedding_model_name,
                self.settings.embedding_device,
            )
            vector_store = VectorStoreManager(
                persist_directory=self.settings.chroma_persist_path,
                collection_name=self.settings.chroma_collection_name,
                embedding_function=embeddings,
            )
        self.vector_store = vector_store
        self.retriever = retriever or DocumentRetriever(self.vector_store)
        self.evaluator = RetrievalEvaluator(self.retriever)
        self.llm_client = llm_client or GeminiLLMClient(self.settings)
        self.query_rewriter = query_rewriter or GeminiQueryRewriter(self.llm_client)

    def ingest_document(
        self,
        file_path: Path,
        original_filename: str,
        *,
        document_id: str | None = None,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        replace_existing: bool = False,
    ) -> DocumentUploadResponse:
        """Extract, clean, split, embed, and persist a document into ChromaDB."""
        doc_id = document_id or uuid.uuid4().hex
        resolved_chunk_size = chunk_size or self.settings.default_chunk_size
        resolved_overlap = (
            self.settings.default_chunk_overlap if chunk_overlap is None else chunk_overlap
        )

        content_hash = _compute_file_sha256(file_path)
        existing = self.registry.find_by_hash(content_hash)
        if existing is not None:
            if not replace_existing:
                raise DuplicateDocumentError(
                    f"'{original_filename}' has already been indexed as '{existing.filename}'.",
                    existing_document_id=existing.document_id,
                )
            self.delete_document(existing.document_id)

        cleaned_docs, page_count = load_document(
            file_path,
            document_id=doc_id,
            source_name=original_filename,
        )
        chunks = split_documents(
            cleaned_docs,
            chunk_size=resolved_chunk_size,
            chunk_overlap=resolved_overlap,
        )

        file_type = cleaned_docs[0].metadata["file_type"]
        file_size = file_path.stat().st_size
        uploaded_at = datetime.now(UTC)

        self.vector_store.add_chunks(chunks)
        try:
            record = DocumentRecord(
                document_id=doc_id,
                filename=original_filename,
                file_type=file_type,
                file_size_bytes=file_size,
                page_count=page_count,
                chunk_count=len(chunks),
                chunk_size=resolved_chunk_size,
                chunk_overlap=resolved_overlap,
                uploaded_at=uploaded_at,
                storage_path=str(file_path),
                content_hash=content_hash,
            )
            self.registry.upsert_document(record)
        except Exception:
            self.vector_store.delete_document(doc_id)
            raise

        return DocumentUploadResponse(
            **record.model_dump(exclude={"storage_path"}),
            message=f"Indexed {len(chunks)} chunks across {page_count} page(s).",
        )

    def reindex_document(
        self,
        document_id: str,
        *,
        chunk_size: int,
        chunk_overlap: int,
    ) -> DocumentUploadResponse | None:
        """Re-split and re-embed an already stored document with updated chunk parameters."""
        record = self.registry.get_document(document_id)
        if record is None:
            return None

        file_path = Path(record.storage_path)
        cleaned_docs, page_count = load_document(
            file_path,
            document_id=document_id,
            source_name=record.filename,
        )
        chunks = split_documents(
            cleaned_docs,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

        self.vector_store.delete_document(document_id)
        self.vector_store.add_chunks(chunks)

        updated = DocumentRecord(
            document_id=record.document_id,
            filename=record.filename,
            file_type=record.file_type,
            file_size_bytes=record.file_size_bytes,
            page_count=page_count,
            chunk_count=len(chunks),
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            uploaded_at=datetime.now(UTC),
            storage_path=record.storage_path,
            content_hash=record.content_hash,
        )
        self.registry.upsert_document(updated)

        return DocumentUploadResponse(
            **updated.model_dump(exclude={"storage_path"}),
            message=f"Re-indexed {len(chunks)} chunks (size={chunk_size}, overlap={chunk_overlap}).",
        )

    def list_documents(self) -> list[DocumentInfo]:
        """Return all indexed documents ordered newest first."""
        return self.registry.list_documents()

    def delete_document(self, document_id: str) -> DeleteDocumentResponse | None:
        """Delete a document from ChromaDB, the registry, and local upload storage."""
        record = self.registry.delete_document(document_id)
        if record is None:
            return None

        deleted_chunks = self.vector_store.delete_document(document_id)
        stored_file = Path(record.storage_path)
        if stored_file.exists() and stored_file.is_file():
            stored_file.unlink(missing_ok=True)

        return DeleteDocumentResponse(
            document_id=document_id,
            deleted_chunks=deleted_chunks,
        )

    def get_document_chunks(
        self, document_id: str, *, limit: int = 100
    ) -> DocumentChunksResponse | None:
        """Return ordered chunks stored in ChromaDB for a specific document."""
        record = self.registry.get_document(document_id)
        if record is None:
            return None

        docs = self.vector_store.get_documents(where={"document_id": document_id})
        views: list[DocumentChunkView] = []
        for idx, doc in enumerate(docs):
            meta = doc.metadata or {}
            chunk_index = int(meta.get("chunk_index", idx))
            page_raw = meta.get("page_number")
            page_num = int(page_raw) if isinstance(page_raw, (int, float)) else None
            views.append(
                DocumentChunkView(
                    chunk_id=str(meta.get("chunk_id") or f"{document_id}:{chunk_index}"),
                    chunk_index=chunk_index,
                    page_number=page_num,
                    content=doc.page_content,
                )
            )

        views.sort(key=lambda c: c.chunk_index)
        return DocumentChunksResponse(
            document=DocumentInfo(**record.model_dump(exclude={"storage_path"})),
            total_chunks=len(views),
            chunks=views[:limit],
        )

    @staticmethod
    def format_context(sources: list[SourceChunk]) -> str:
        """Format retrieved chunks into numbered context blocks for grounded prompting."""
        blocks: list[str] = []
        for src in sources:
            page_label = f"Page {src.page_number}" if src.page_number is not None else "Page N/A"
            blocks.append(
                f"[Source {src.source_index}] Document: {src.source_name} | {page_label}\n"
                f"{src.excerpt}"
            )
        return "\n\n---\n\n".join(blocks)

    def build_messages(
        self,
        query: str,
        sources: list[SourceChunk],
        history: list[ChatMessage],
    ) -> list[BaseMessage]:
        """Construct system, history, and grounded user messages for Gemini."""
        messages: list[BaseMessage] = [SystemMessage(content=_GROUNDED_SYSTEM_PROMPT)]

        for turn in history[-8:]:
            if turn.role == "user":
                messages.append(HumanMessage(content=turn.content))
            else:
                messages.append(AIMessage(content=turn.content))

        context_block = self.format_context(sources)
        user_prompt = (
            f"Retrieved Context:\n{context_block}\n\n"
            f"User Question:\n{query}\n\n"
            "Provide a clear, well-structured, strictly grounded answer with [Source N] citations."
        )
        messages.append(HumanMessage(content=user_prompt))
        return messages

    async def stream_chat_events(self, request: ChatRequest) -> AsyncIterator[dict[str, Any]]:
        """Execute retrieval and stream structured SSE event payloads."""
        try:
            resolved_model = validate_model_name(
                request.model, self.settings.default_gemini_model
            )
        except LLMConfigurationError as exc:
            yield {
                "event": "error",
                "data": {"code": "invalid_model", "message": str(exc), "retryable": False},
            }
            return

        effective_query = request.query.strip()
        if request.enable_query_rewrite and self.query_rewriter is not None:
            effective_query = await self.query_rewriter.rewrite(
                effective_query, request.history
            )

        retriever_config = RetrieverConfig(
            top_k=request.top_k,
            document_ids=request.document_ids,
            filters=request.filters,
            retrieval_mode=request.retrieval_mode,
            enable_rerank=request.enable_rerank,
        )

        sources, _docs, trace = await asyncio.to_thread(
            self.retriever.retrieve,
            effective_query,
            config=retriever_config,
        )
        trace.original_query = request.query
        trace.effective_query = effective_query

        yield {
            "event": "sources",
            "data": {
                "sources": [src.model_dump() for src in sources],
                "trace": trace.model_dump(),
            },
        }

        if not sources:
            no_docs_msg = (
                "No relevant document chunks were found. Please upload a PDF, DOCX, or TXT "
                "document (or broaden your document filter) and ask again."
            )
            yield {"event": "token", "data": {"content": no_docs_msg}}
            if request.session_id:
                await asyncio.to_thread(
                    self.chat_history.append_exchange,
                    session_id=request.session_id,
                    user_query=request.query,
                    assistant_content=no_docs_msg,
                    sources=[],
                    trace=trace,
                    model=resolved_model,
                    retrieval_ms=trace.retrieval_ms,
                    generation_ms=0.0,
                )
            yield {
                "event": "done",
                "data": {
                    "model": resolved_model,
                    "retrieval_ms": trace.retrieval_ms,
                    "generation_ms": 0.0,
                    "source_count": 0,
                    "session_id": request.session_id,
                },
            }
            return

        messages = self.build_messages(request.query, sources, request.history)
        gen_started = time.perf_counter()
        assistant_chunks: list[str] = []

        try:
            async for token in self.llm_client.astream_chat(
                messages, model_name=resolved_model
            ):
                assistant_chunks.append(token)
                yield {"event": "token", "data": {"content": token}}

            gen_ms = round((time.perf_counter() - gen_started) * 1000.0, 2)
            full_answer = "".join(assistant_chunks)
            if request.session_id and full_answer:
                await asyncio.to_thread(
                    self.chat_history.append_exchange,
                    session_id=request.session_id,
                    user_query=request.query,
                    assistant_content=full_answer,
                    sources=sources,
                    trace=trace,
                    model=resolved_model,
                    retrieval_ms=trace.retrieval_ms,
                    generation_ms=gen_ms,
                )

            yield {
                "event": "done",
                "data": {
                    "model": resolved_model,
                    "retrieval_ms": trace.retrieval_ms,
                    "generation_ms": gen_ms,
                    "source_count": len(sources),
                    "session_id": request.session_id,
                },
            }
        except LLMConfigurationError as exc:
            yield {
                "event": "error",
                "data": {
                    "code": "configuration_error",
                    "message": str(exc),
                    "retryable": False,
                },
            }
        except LLMRateLimitError as exc:
            yield {
                "event": "error",
                "data": {
                    "code": "rate_limit",
                    "message": str(exc),
                    "retryable": True,
                },
            }
        except LLMServiceError as exc:
            yield {
                "event": "error",
                "data": {
                    "code": "llm_error",
                    "message": str(exc),
                    "retryable": True,
                },
            }
        except Exception as exc:
            yield {
                "event": "error",
                "data": {
                    "code": "internal_error",
                    "message": f"Unexpected error during generation: {type(exc).__name__}",
                    "retryable": False,
                },
            }


def format_sse_event(event: str, data: dict[str, Any]) -> str:
    """Serialize an event dictionary into Server-Sent Events wire format."""
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"

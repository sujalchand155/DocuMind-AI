"""Pydantic schemas for documents, retrieval sources, chat requests, and health."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class DocumentRecord(BaseModel):
    """Internal persisted metadata record for an indexed document."""

    document_id: str
    filename: str
    file_type: Literal["pdf", "docx", "txt"]
    file_size_bytes: int
    page_count: int
    chunk_count: int
    chunk_size: int
    chunk_overlap: int
    uploaded_at: datetime
    storage_path: str
    content_hash: str | None = None


class DocumentInfo(BaseModel):
    """Public metadata view for an indexed document."""

    document_id: str
    filename: str
    file_type: Literal["pdf", "docx", "txt"]
    file_size_bytes: int
    page_count: int
    chunk_count: int
    chunk_size: int
    chunk_overlap: int
    uploaded_at: datetime


class DocumentUploadResponse(DocumentInfo):
    """Response returned after successful document ingestion."""

    message: str


class DocumentListResponse(BaseModel):
    """Response returned by GET /api/documents."""

    documents: list[DocumentInfo]
    total: int


class DeleteDocumentResponse(BaseModel):
    """Response returned by DELETE /api/documents/{document_id}."""

    document_id: str
    deleted_chunks: int
    status: Literal["deleted"] = "deleted"


class ReindexRequest(BaseModel):
    """Request payload for POST /api/documents/{document_id}/reindex."""

    chunk_size: int = Field(default=1000, ge=100, le=8000)
    chunk_overlap: int = Field(default=200, ge=0, le=4000)


class DocumentChunkView(BaseModel):
    """Single indexed chunk preview for document inspection."""

    chunk_id: str
    chunk_index: int
    page_number: int | None = None
    content: str


class DocumentChunksResponse(BaseModel):
    """Response returned by GET /api/documents/{document_id}/chunks."""

    document: DocumentInfo
    total_chunks: int
    chunks: list[DocumentChunkView]


class SourceChunk(BaseModel):
    """Retrieved document chunk returned to the UI for citation and preview."""

    source_index: int
    document_id: str
    source_name: str
    file_type: str
    page_number: int | None = None
    chunk_index: int = 0
    score: float | None = None
    excerpt: str


class ChatMessage(BaseModel):
    """Single conversational turn for extensible multi-turn history."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=16000)


RetrievalMode = Literal["semantic", "hybrid"]


class ChatRequest(BaseModel):
    """Request payload for POST /api/chat."""

    query: str = Field(..., min_length=1, max_length=8000)
    model: str | None = None
    top_k: int = Field(default=4, ge=1, le=20)
    document_ids: list[str] | None = None
    history: list[ChatMessage] = Field(default_factory=list)
    filters: dict[str, Any] | None = None
    enable_query_rewrite: bool = False
    retrieval_mode: RetrievalMode = "semantic"
    enable_rerank: bool = False
    session_id: str | None = None


class RetrievalTrace(BaseModel):
    """Structured telemetry hook for retrieval evaluation and debugging."""

    original_query: str
    effective_query: str
    chunk_ids: list[str]
    scores: list[float]
    retrieval_ms: float
    top_k: int
    filters: dict[str, Any] | None = None
    retrieval_mode: RetrievalMode = "semantic"
    reranked: bool = False


class StoredChatMessage(BaseModel):
    """Persisted conversational turn with optional source citations and telemetry."""

    id: str
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    sources: list[SourceChunk] = Field(default_factory=list)
    trace: RetrievalTrace | None = None
    model: str | None = None
    retrieval_ms: float | None = None
    generation_ms: float | None = None


class ChatSessionSummary(BaseModel):
    """Lightweight summary of a persisted chat session."""

    session_id: str
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class ChatSessionDetail(ChatSessionSummary):
    """Full persisted chat session with message history."""

    messages: list[StoredChatMessage] = Field(default_factory=list)


class ChatSessionListResponse(BaseModel):
    """Response returned by GET /api/chats."""

    sessions: list[ChatSessionSummary]
    total: int


class DeleteChatSessionResponse(BaseModel):
    """Response returned by DELETE /api/chats/{session_id}."""

    session_id: str
    status: Literal["deleted"] = "deleted"


class EvalTestCase(BaseModel):
    """Single retrieval benchmark test case."""

    query: str = Field(..., min_length=1, max_length=2000)
    expected_keywords: list[str] = Field(default_factory=list)
    expected_document_ids: list[str] = Field(default_factory=list)


class EvalRequest(BaseModel):
    """Request payload for POST /api/evaluate."""

    cases: list[EvalTestCase] = Field(..., min_length=1, max_length=50)
    top_k: int = Field(default=4, ge=1, le=20)
    retrieval_mode: RetrievalMode = "semantic"
    enable_rerank: bool = False
    document_ids: list[str] | None = None


class EvalCaseResult(BaseModel):
    """Retrieval evaluation metrics for a single test query."""

    query: str
    hit: bool
    reciprocal_rank: float
    keyword_coverage: float
    top_score: float
    retrieval_ms: float
    retrieved_document_ids: list[str]


class EvalResponse(BaseModel):
    """Aggregate retrieval evaluation report."""

    total_cases: int
    hit_rate: float
    mrr: float
    avg_keyword_coverage: float
    avg_retrieval_ms: float
    retrieval_mode: RetrievalMode
    reranked: bool
    results: list[EvalCaseResult]


class HealthResponse(BaseModel):
    """Response returned by GET /api/health."""

    status: Literal["ok", "degraded"]
    embedding_model: str
    vector_store_ready: bool
    document_count: int
    default_model: str
    supported_models: list[str]
    api_key_configured: bool

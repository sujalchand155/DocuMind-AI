"""FastAPI endpoints for document management, health checks, and SSE chat streaming."""

import asyncio
from pathlib import Path
import re
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import StreamingResponse

from app.config import SUPPORTED_GEMINI_MODELS
from app.rag.document_loader import DocumentLoadError, get_file_type
from app.rag.rag_pipeline import DuplicateDocumentError, RAGPipeline, format_sse_event
from app.rag.text_splitter import TextSplitError
from app.schemas import (
    ChatRequest,
    ChatSessionDetail,
    ChatSessionListResponse,
    DeleteChatSessionResponse,
    DeleteDocumentResponse,
    DocumentChunksResponse,
    DocumentListResponse,
    DocumentUploadResponse,
    EvalRequest,
    EvalResponse,
    HealthResponse,
    ReindexRequest,
)

router = APIRouter(prefix="/api", tags=["DocuMind AI"])

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def get_pipeline(request: Request) -> RAGPipeline:
    """Resolve the active RAGPipeline from FastAPI app state."""
    return request.app.state.rag_pipeline


def _sanitize_filename(filename: str | None) -> str:
    base = Path(filename or "document.txt").name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned or "document.txt"


@router.get("/health", response_model=HealthResponse)
async def health_check(pipeline: RAGPipeline = Depends(get_pipeline)) -> HealthResponse:
    """Return service readiness, embedding model, document count, and Gemini model options."""
    try:
        _ = pipeline.vector_store.get_chunk_count()
        vector_ready = True
    except Exception:
        vector_ready = False

    return HealthResponse(
        status="ok" if vector_ready else "degraded",
        embedding_model=pipeline.settings.embedding_model_name,
        vector_store_ready=vector_ready,
        document_count=pipeline.registry.count(),
        default_model=pipeline.settings.default_gemini_model,
        supported_models=list(SUPPORTED_GEMINI_MODELS),
        api_key_configured=pipeline.settings.api_key_configured,
    )


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> DocumentListResponse:
    """List all indexed documents with metadata and chunk counts."""
    docs = pipeline.list_documents()
    return DocumentListResponse(documents=docs, total=len(docs))


@router.post(
    "/documents/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    chunk_size: int | None = Form(default=None),
    chunk_overlap: int | None = Form(default=None),
    replace_existing: bool = Form(default=False),
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> DocumentUploadResponse:
    """Upload, parse, chunk, embed, and persist a PDF, DOCX, or TXT document."""
    original_name = Path(file.filename or "").name
    if not original_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must include a filename.",
        )

    try:
        get_file_type(Path(original_name))
    except DocumentLoadError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    doc_id = uuid.uuid4().hex
    safe_name = _sanitize_filename(original_name)
    target_path = pipeline.settings.upload_path / f"{doc_id}_{safe_name}"
    max_bytes = pipeline.settings.max_upload_size_mb * 1024 * 1024

    total_written = 0
    try:
        with target_path.open("wb") as out_file:
            while chunk := await file.read(1024 * 1024):
                total_written += len(chunk)
                if total_written > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {pipeline.settings.max_upload_size_mb} MB.",
                    )
                out_file.write(chunk)

        if total_written == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
            )

        return await asyncio.to_thread(
            pipeline.ingest_document,
            target_path,
            original_name,
            document_id=doc_id,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            replace_existing=replace_existing,
        )
    except HTTPException:
        target_path.unlink(missing_ok=True)
        raise
    except DuplicateDocumentError as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except (DocumentLoadError, TextSplitError) as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except Exception as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document ingestion failed: {exc}",
        ) from exc
    finally:
        await file.close()


@router.post("/documents/{document_id}/reindex", response_model=DocumentUploadResponse)
async def reindex_document(
    document_id: str,
    payload: ReindexRequest,
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> DocumentUploadResponse:
    """Re-split and re-embed an already indexed document with new chunk settings."""
    try:
        result = await asyncio.to_thread(
            pipeline.reindex_document,
            document_id,
            chunk_size=payload.chunk_size,
            chunk_overlap=payload.chunk_overlap,
        )
    except (DocumentLoadError, TextSplitError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )
    return result


@router.delete("/documents/{document_id}", response_model=DeleteDocumentResponse)
async def delete_document(
    document_id: str,
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> DeleteDocumentResponse:
    """Delete an indexed document and its persisted ChromaDB chunks."""
    result = await asyncio.to_thread(pipeline.delete_document, document_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )
    return result


@router.get("/documents/{document_id}/chunks", response_model=DocumentChunksResponse)
async def get_document_chunks(
    document_id: str,
    limit: int = 100,
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> DocumentChunksResponse:
    """Inspect ordered indexed chunks stored in ChromaDB for a document."""
    bounded_limit = max(1, min(limit, 500))
    result = await asyncio.to_thread(
        pipeline.get_document_chunks, document_id, limit=bounded_limit
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )
    return result


@router.post("/chat")
async def chat_stream(
    payload: ChatRequest,
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> StreamingResponse:
    """Stream retrieved source citations and Gemini Markdown tokens over SSE."""

    async def event_generator():
        async for item in pipeline.stream_chat_events(payload):
            yield format_sse_event(item["event"], item["data"])

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/chats", response_model=ChatSessionListResponse)
async def list_chat_sessions(
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> ChatSessionListResponse:
    """List persisted conversation sessions ordered most recently updated first."""
    sessions = await asyncio.to_thread(pipeline.chat_history.list_sessions)
    return ChatSessionListResponse(sessions=sessions, total=len(sessions))


@router.get("/chats/{session_id}", response_model=ChatSessionDetail)
async def get_chat_session(
    session_id: str,
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> ChatSessionDetail:
    """Load a persisted conversation session with its full message history."""
    session = await asyncio.to_thread(pipeline.chat_history.get_session, session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found.",
        )
    return session


@router.delete("/chats/{session_id}", response_model=DeleteChatSessionResponse)
async def delete_chat_session(
    session_id: str,
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> DeleteChatSessionResponse:
    """Delete a persisted conversation session."""
    deleted = await asyncio.to_thread(pipeline.chat_history.delete_session, session_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found.",
        )
    return DeleteChatSessionResponse(session_id=session_id)


@router.post("/evaluate", response_model=EvalResponse)
async def evaluate_retrieval(
    payload: EvalRequest,
    pipeline: RAGPipeline = Depends(get_pipeline),
) -> EvalResponse:
    """Run retrieval quality evaluation (Hit Rate, MRR, keyword coverage) over benchmark cases."""
    return await asyncio.to_thread(pipeline.evaluator.evaluate, payload)

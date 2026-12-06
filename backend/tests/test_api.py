"""API integration tests for health, document lifecycle, and SSE streaming chat."""

from collections.abc import AsyncIterator
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.rag.llm import LLMRateLimitError
from app.rag.rag_pipeline import RAGPipeline
from app.rag.retriever import DocumentRetriever
from app.rag.vector_store import VectorStoreManager
from app.storage.document_registry import DocumentRegistry
from tests.test_document_loader import _build_minimal_pdf
from tests.test_vector_store import DeterministicFakeEmbeddings


class FakeStreamingLLMClient:
    """Mock Gemini client for deterministic SSE endpoint testing."""

    def __init__(self, *, raise_rate_limit: bool = False) -> None:
        self.raise_rate_limit = raise_rate_limit
        self.last_messages = None
        self.last_model = None

    async def astream_chat(
        self,
        messages,
        *,
        model_name: str | None = None,
        max_attempts: int = 3,
    ) -> AsyncIterator[str]:
        self.last_messages = messages
        self.last_model = model_name
        if self.raise_rate_limit:
            raise LLMRateLimitError("Rate limit exceeded.")
        for part in ("DocuMind ", "answered [Source 1]."):
            yield part

    async def agenerate(
        self,
        messages,
        *,
        model_name: str | None = None,
        temperature: float | None = None,
    ) -> str:
        return "hybrid BM25 ChromaDB retrieval"


def _build_test_client(
    tmp_path: Path, *, raise_rate_limit: bool = False
) -> tuple[TestClient, FakeStreamingLLMClient]:
    settings = Settings(
        _env_file=None,
        GOOGLE_API_KEY="fake-api-key",
        chroma_persist_dir=tmp_path / "chroma",
        upload_dir=tmp_path / "uploads",
        registry_path=tmp_path / "registry.json",
        chat_history_path=tmp_path / "chat_sessions.json",
    )
    settings.ensure_directories()
    registry = DocumentRegistry(settings.registry_file_path)
    vector_store = VectorStoreManager(
        persist_directory=settings.chroma_persist_path,
        collection_name="api_test_collection",
        embedding_function=DeterministicFakeEmbeddings(),
    )
    retriever = DocumentRetriever(vector_store)
    fake_llm = FakeStreamingLLMClient(raise_rate_limit=raise_rate_limit)
    pipeline = RAGPipeline(
        settings=settings,
        registry=registry,
        vector_store=vector_store,
        retriever=retriever,
        llm_client=fake_llm,  # type: ignore[arg-type]
    )
    app = create_app(settings=settings, rag_pipeline=pipeline)
    return TestClient(app), fake_llm


def _parse_sse_events(raw_body: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw_body.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = ""
        data_line = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event_name = line[len("event: ") :].strip()
            elif line.startswith("data: "):
                data_line = line[len("data: ") :].strip()
        if event_name and data_line:
            events.append((event_name, json.loads(data_line)))
    return events


def test_health_endpoint(tmp_path: Path) -> None:
    client, _ = _build_test_client(tmp_path)
    with client:
        resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["vector_store_ready"] is True
    assert body["document_count"] == 0
    assert body["api_key_configured"] is True
    assert "gemini-3.8-flash" in body["supported_models"]


def test_upload_list_chat_sse_and_delete_lifecycle(tmp_path: Path) -> None:
    client, fake_llm = _build_test_client(tmp_path)
    with client:
        # 1. Empty corpus chat gracefully responds
        empty_chat = client.post("/api/chat", json={"query": "What is inside?"})
        assert empty_chat.status_code == 200
        empty_events = _parse_sse_events(empty_chat.text)
        assert [name for name, _ in empty_events] == ["sources", "token", "done"]
        assert empty_events[0][1]["sources"] == []

        # 2. Upload PDF
        pdf_bytes = _build_minimal_pdf("DocuMind RAG stores chunks in ChromaDB.")
        upload_resp = client.post(
            "/api/documents/upload",
            files={"file": ("overview.pdf", pdf_bytes, "application/pdf")},
            data={"chunk_size": "500", "chunk_overlap": "50"},
        )
        assert upload_resp.status_code == 201
        uploaded = upload_resp.json()
        doc_id = uploaded["document_id"]
        assert uploaded["filename"] == "overview.pdf"
        assert uploaded["file_type"] == "pdf"
        assert uploaded["page_count"] == 1
        assert uploaded["chunk_count"] >= 1

        # 3. List documents
        list_resp = client.get("/api/documents")
        assert list_resp.status_code == 200
        assert list_resp.json()["total"] == 1
        assert list_resp.json()["documents"][0]["document_id"] == doc_id

        # 4. Streaming chat with source citations
        chat_resp = client.post(
            "/api/chat",
            json={
                "query": "Where does DocuMind store chunks?",
                "model": "gemini-4-hydrogen",
                "top_k": 3,
            },
        )
        assert chat_resp.status_code == 200
        assert chat_resp.headers["content-type"].startswith("text/event-stream")
        events = _parse_sse_events(chat_resp.text)

        event_names = [name for name, _ in events]
        assert event_names[0] == "sources"
        assert event_names[-1] == "done"
        assert "token" in event_names

        sources = events[0][1]["sources"]
        assert len(sources) == 1
        assert sources[0]["source_name"] == "overview.pdf"
        assert sources[0]["page_number"] == 1
        assert "ChromaDB" in sources[0]["excerpt"]

        full_answer = "".join(
            data["content"] for name, data in events if name == "token"
        )
        assert full_answer == "DocuMind answered [Source 1]."
        assert fake_llm.last_model == "gemini-4-hydrogen"

        # 5. Delete document and confirm 404 on repeat
        del_resp = client.delete(f"/api/documents/{doc_id}")
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted_chunks"] >= 1

        del_again = client.delete(f"/api/documents/{doc_id}")
        assert del_again.status_code == 404

        assert client.get("/api/documents").json()["total"] == 0


def test_upload_validation_and_rate_limit_sse_error(tmp_path: Path) -> None:
    client, _ = _build_test_client(tmp_path, raise_rate_limit=True)
    with client:
        bad_ext = client.post(
            "/api/documents/upload",
            files={"file": ("malware.exe", b"123", "application/octet-stream")},
        )
        assert bad_ext.status_code == 400

        empty_txt = client.post(
            "/api/documents/upload",
            files={"file": ("empty.txt", b"", "text/plain")},
        )
        assert empty_txt.status_code == 400

        ok_txt = client.post(
            "/api/documents/upload",
            files={"file": ("guide.txt", b"Gemini rate limit test content.", "text/plain")},
        )
        assert ok_txt.status_code == 201

        chat_resp = client.post("/api/chat", json={"query": "Test rate limit"})
        events = _parse_sse_events(chat_resp.text)
        assert events[0][0] == "sources"
        assert events[-1][0] == "error"
        assert events[-1][1]["code"] == "rate_limit"
        assert events[-1][1]["retryable"] is True

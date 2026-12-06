"""Tests for Phase 5 advanced RAG features: hybrid search, reranking, query rewrite, chat history, and evaluation."""

from pathlib import Path

from langchain_core.documents import Document

from app.rag.retriever import (
    DocumentRetriever,
    LexicalOverlapReranker,
    RetrieverConfig,
    bm25_search,
    reciprocal_rank_fusion,
)
from app.rag.vector_store import VectorStoreManager
from app.schemas import EvalRequest, EvalTestCase
from app.storage.chat_history import ChatHistoryStore
from tests.test_api import _build_test_client, _parse_sse_events
from tests.test_vector_store import DeterministicFakeEmbeddings


def test_bm25_hybrid_rrf_and_lexical_reranker(tmp_path: Path) -> None:
    store = VectorStoreManager(
        persist_directory=tmp_path / "chroma",
        collection_name="hybrid_test",
        embedding_function=DeterministicFakeEmbeddings(),
    )
    docs = [
        Document(
            page_content="Reciprocal Rank Fusion combines BM25 lexical matching with dense vectors.",
            metadata={
                "document_id": "doc-rrf",
                "chunk_id": "doc-rrf:0",
                "chunk_index": 0,
                "source_name": "hybrid.txt",
                "file_type": "txt",
                "page_number": 1,
            },
        ),
        Document(
            page_content="General deployment instructions for uvicorn and frontend servers.",
            metadata={
                "document_id": "doc-deploy",
                "chunk_id": "doc-deploy:0",
                "chunk_index": 0,
                "source_name": "deploy.txt",
                "file_type": "txt",
                "page_number": 1,
            },
        ),
    ]
    store.add_chunks(docs)

    bm25_hits = bm25_search("BM25 Reciprocal Rank Fusion", docs, k=2)
    assert len(bm25_hits) == 1
    assert bm25_hits[0][0].metadata["document_id"] == "doc-rrf"

    fused = reciprocal_rank_fusion(
        [(docs[1], 0.5), (docs[0], 0.4)],
        bm25_hits,
    )
    assert fused[0][0].metadata["document_id"] == "doc-rrf"

    reranked = LexicalOverlapReranker().rerank(
        "Reciprocal Rank Fusion BM25",
        [(docs[1], 0.9), (docs[0], 0.5)],
        top_k=2,
    )
    assert reranked[0][0].metadata["document_id"] == "doc-rrf"

    retriever = DocumentRetriever(store)
    sources, _, trace = retriever.retrieve(
        "BM25 Reciprocal Rank Fusion",
        config=RetrieverConfig(top_k=2, retrieval_mode="hybrid", enable_rerank=True),
    )
    assert trace.retrieval_mode == "hybrid"
    assert trace.reranked is True
    assert sources[0].document_id == "doc-rrf"


def test_chat_history_persistence_and_api_endpoints(tmp_path: Path) -> None:
    store = ChatHistoryStore(tmp_path / "unit_chat_sessions.json")
    session = store.append_exchange(
        session_id="sess-1",
        user_query="What is DocuMind AI?",
        assistant_content="DocuMind AI is a grounded RAG workspace.",
        model="gemini-3.8-flash",
    )
    assert session.message_count == 2
    assert len(store.list_sessions()) == 1

    client, _ = _build_test_client(tmp_path / "api")
    with client:
        up = client.post(
            "/api/documents/upload",
            files={
                "file": (
                    "rag_notes.txt",
                    b"Hybrid search blends BM25 keyword search with ChromaDB vector similarity.",
                    "text/plain",
                )
            },
        )
        assert up.status_code == 201
        doc_id = up.json()["document_id"]

        chat_resp = client.post(
            "/api/chat",
            json={
                "query": "How does hybrid search work?",
                "session_id": "sess-live-1",
                "retrieval_mode": "hybrid",
                "enable_rerank": True,
                "enable_query_rewrite": True,
                "history": [{"role": "user", "content": "Tell me about retrieval."}],
            },
        )
        assert chat_resp.status_code == 200
        events = _parse_sse_events(chat_resp.text)
        assert events[0][0] == "sources"
        assert events[0][1]["trace"]["retrieval_mode"] == "hybrid"
        assert events[0][1]["trace"]["reranked"] is True
        assert events[-1][0] == "done"
        assert events[-1][1]["session_id"] == "sess-live-1"

        sessions_resp = client.get("/api/chats")
        assert sessions_resp.status_code == 200
        assert sessions_resp.json()["total"] == 1

        detail_resp = client.get("/api/chats/sess-live-1")
        assert detail_resp.status_code == 200
        assert len(detail_resp.json()["messages"]) == 2

        eval_resp = client.post(
            "/api/evaluate",
            json=EvalRequest(
                cases=[
                    EvalTestCase(
                        query="BM25 keyword search ChromaDB",
                        expected_keywords=["BM25", "ChromaDB"],
                        expected_document_ids=[doc_id],
                    )
                ],
                top_k=3,
                retrieval_mode="hybrid",
                enable_rerank=True,
            ).model_dump(),
        )
        assert eval_resp.status_code == 200
        eval_body = eval_resp.json()
        assert eval_body["hit_rate"] == 1.0
        assert eval_body["mrr"] == 1.0
        assert eval_body["avg_keyword_coverage"] == 1.0

        del_resp = client.delete("/api/chats/sess-live-1")
        assert del_resp.status_code == 200
        assert client.get("/api/chats").json()["total"] == 0


def test_evaluate_empty_corpus_returns_zero_metrics(tmp_path: Path) -> None:
    client, _ = _build_test_client(tmp_path)
    with client:
        resp = client.post(
            "/api/evaluate",
            json=EvalRequest(
                cases=[
                    EvalTestCase(
                        query="nonexistent topic",
                        expected_keywords=["missing"],
                    )
                ],
                top_k=3,
                retrieval_mode="semantic",
                enable_rerank=False,
            ).model_dump(),
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["hit_rate"] == 0.0
    assert body["mrr"] == 0.0
    assert body["avg_keyword_coverage"] == 0.0

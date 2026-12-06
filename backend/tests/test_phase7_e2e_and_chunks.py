"""Phase 7 tests: document chunk inspection endpoint and real all-MiniLM-L6-v2 semantic retrieval."""

from pathlib import Path

from langchain_core.documents import Document

from app.rag.embeddings import get_embeddings
from app.rag.retriever import DocumentRetriever, RetrieverConfig
from app.rag.vector_store import VectorStoreManager
from tests.test_api import _build_test_client


def test_document_chunks_endpoint_and_404(tmp_path: Path) -> None:
    client, _ = _build_test_client(tmp_path)
    with client:
        missing = client.get("/api/documents/nonexistent-id/chunks")
        assert missing.status_code == 404

        text = "\n\n".join(
            f"Section {i}: ChromaDB stores document chunks with metadata."
            for i in range(15)
        ).encode("utf-8")
        up = client.post(
            "/api/documents/upload",
            files={"file": ("sections.txt", text, "text/plain")},
            data={"chunk_size": "200", "chunk_overlap": "20"},
        )
        assert up.status_code == 201
        doc_id = up.json()["document_id"]

        chunks_resp = client.get(f"/api/documents/{doc_id}/chunks")
        assert chunks_resp.status_code == 200
        body = chunks_resp.json()
        assert body["document"]["document_id"] == doc_id
        assert body["total_chunks"] >= 2
        indices = [c["chunk_index"] for c in body["chunks"]]
        assert indices == sorted(indices)


def test_real_huggingface_all_minilm_semantic_and_hybrid_retrieval(
    tmp_path: Path,
) -> None:
    embeddings = get_embeddings("sentence-transformers/all-MiniLM-L6-v2", "cpu")
    store = VectorStoreManager(
        persist_directory=tmp_path / "real_chroma",
        collection_name="real_minilm_test",
        embedding_function=embeddings,
    )
    store.add_chunks(
        [
            Document(
                page_content=(
                    "Transformer neural networks rely on self-attention mechanisms and "
                    "gradient descent backpropagation during training."
                ),
                metadata={
                    "document_id": "doc-ml",
                    "chunk_id": "doc-ml:0",
                    "chunk_index": 0,
                    "source_name": "transformers.pdf",
                    "file_type": "pdf",
                    "page_number": 1,
                },
            ),
            Document(
                page_content=(
                    "To bake crusty sourdough bread, ferment the starter overnight and "
                    "preheat a cast iron Dutch oven to 450 degrees Fahrenheit."
                ),
                metadata={
                    "document_id": "doc-bake",
                    "chunk_id": "doc-bake:0",
                    "chunk_index": 0,
                    "source_name": "sourdough.txt",
                    "file_type": "txt",
                    "page_number": 1,
                },
            ),
        ]
    )

    retriever = DocumentRetriever(store)

    ml_sources, _, _ = retriever.retrieve(
        "How do attention layers and deep learning models train?",
        config=RetrieverConfig(top_k=2, retrieval_mode="semantic"),
    )
    assert ml_sources[0].document_id == "doc-ml"
    assert ml_sources[0].score is not None and ml_sources[0].score > ml_sources[1].score

    bake_sources, _, _ = retriever.retrieve(
        "sourdough Dutch oven temperature",
        config=RetrieverConfig(top_k=2, retrieval_mode="hybrid", enable_rerank=True),
    )
    assert bake_sources[0].document_id == "doc-bake"

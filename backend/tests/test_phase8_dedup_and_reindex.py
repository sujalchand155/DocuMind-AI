"""Phase 8 tests: root discovery endpoint, SHA-256 duplicate protection, replace_existing, and reindexing."""

from pathlib import Path

from tests.test_api import _build_test_client


def test_root_discovery_and_duplicate_upload_protection(tmp_path: Path) -> None:
    client, _ = _build_test_client(tmp_path)
    with client:
        root_resp = client.get("/")
        assert root_resp.status_code == 200
        assert root_resp.json()["health"] == "/api/health"

        payload = b"DocuMind AI deduplication and reindex verification text. " * 20

        first = client.post(
            "/api/documents/upload",
            files={"file": ("report.txt", payload, "text/plain")},
            data={"chunk_size": "300", "chunk_overlap": "30"},
        )
        assert first.status_code == 201
        first_doc_id = first.json()["document_id"]
        first_chunks = first.json()["chunk_count"]
        assert first_chunks >= 2

        # Uploading identical content without replace_existing returns 409 Conflict
        dup = client.post(
            "/api/documents/upload",
            files={"file": ("report_copy.txt", payload, "text/plain")},
        )
        assert dup.status_code == 409
        assert "already been indexed" in dup.json()["detail"]

        # Uploading with replace_existing=true replaces the previous record cleanly
        replaced = client.post(
            "/api/documents/upload",
            files={"file": ("report_v2.txt", payload, "text/plain")},
            data={
                "chunk_size": "500",
                "chunk_overlap": "50",
                "replace_existing": "true",
            },
        )
        assert replaced.status_code == 201
        replaced_id = replaced.json()["document_id"]
        assert replaced_id != first_doc_id
        assert client.get("/api/documents").json()["total"] == 1

        # Re-index existing document in-place with smaller chunks
        reindexed = client.post(
            f"/api/documents/{replaced_id}/reindex",
            json={"chunk_size": 150, "chunk_overlap": 20},
        )
        assert reindexed.status_code == 200
        assert reindexed.json()["document_id"] == replaced_id
        assert reindexed.json()["chunk_size"] == 150
        assert reindexed.json()["chunk_count"] > replaced.json()["chunk_count"]

        missing_reindex = client.post(
            "/api/documents/missing-doc/reindex",
            json={"chunk_size": 500, "chunk_overlap": 50},
        )
        assert missing_reindex.status_code == 404


def test_cors_origins_env_parsing(monkeypatch) -> None:
    from app.config import Settings

    monkeypatch.setenv("CORS_ORIGINS", "https://app.vercel.app/, http://localhost:3000")
    s1 = Settings(_env_file=None)
    assert s1.cors_origins == ["https://app.vercel.app", "http://localhost:3000"]

    monkeypatch.setenv("CORS_ORIGINS", '["https://prod.example.com/"]')
    s2 = Settings(_env_file=None)
    assert s2.cors_origins == ["https://prod.example.com"]

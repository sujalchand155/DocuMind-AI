"""Thread-safe atomic JSON registry for tracking uploaded and indexed documents."""

import json
import os
import threading
from pathlib import Path

from app.schemas import DocumentInfo, DocumentRecord


class DocumentRegistry:
    """Persists document metadata on disk using atomic file replacement."""

    def __init__(self, registry_path: Path) -> None:
        self.registry_path = registry_path
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _read_all(self) -> dict[str, DocumentRecord]:
        if not self.registry_path.exists():
            return {}
        raw_text = self.registry_path.read_text(encoding="utf-8").strip()
        if not raw_text:
            return {}
        payload = json.loads(raw_text)
        return {
            doc_id: DocumentRecord.model_validate(item)
            for doc_id, item in payload.items()
        }

    def _write_all(self, records: dict[str, DocumentRecord]) -> None:
        serializable = {
            doc_id: record.model_dump(mode="json")
            for doc_id, record in records.items()
        }
        tmp_path = self.registry_path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(serializable, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(tmp_path, self.registry_path)

    def upsert_document(self, record: DocumentRecord) -> DocumentRecord:
        """Insert or update a document record atomically."""
        with self._lock:
            records = self._read_all()
            records[record.document_id] = record
            self._write_all(records)
            return record

    def get_document(self, document_id: str) -> DocumentRecord | None:
        """Fetch a single document record by ID."""
        with self._lock:
            return self._read_all().get(document_id)

    def find_by_hash(self, content_hash: str) -> DocumentRecord | None:
        """Find an existing document record matching a SHA-256 content hash."""
        with self._lock:
            for record in self._read_all().values():
                if record.content_hash == content_hash:
                    return record
        return None

    def list_documents(self) -> list[DocumentInfo]:
        """Return all documents ordered from newest to oldest."""
        with self._lock:
            records = list(self._read_all().values())
        records.sort(key=lambda r: r.uploaded_at, reverse=True)
        return [
            DocumentInfo(**record.model_dump(exclude={"storage_path"}))
            for record in records
        ]

    def delete_document(self, document_id: str) -> DocumentRecord | None:
        """Delete a document record and return the removed entry if found."""
        with self._lock:
            records = self._read_all()
            removed = records.pop(document_id, None)
            if removed is not None:
                self._write_all(records)
            return removed

    def count(self) -> int:
        """Return the number of indexed documents."""
        with self._lock:
            return len(self._read_all())

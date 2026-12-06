"""Thread-safe atomic JSON store for persisted conversation history."""

from datetime import UTC, datetime
import json
import os
from pathlib import Path
import threading
import uuid

from app.schemas import (
    ChatSessionDetail,
    ChatSessionSummary,
    RetrievalTrace,
    SourceChunk,
    StoredChatMessage,
)


def _derive_title(query: str) -> str:
    cleaned = " ".join(query.strip().split())
    if len(cleaned) <= 56:
        return cleaned or "New Conversation"
    return f"{cleaned[:53]}..."


class ChatHistoryStore:
    """Persists multi-turn chat sessions atomically on disk."""

    def __init__(self, history_path: Path) -> None:
        self.history_path = history_path
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _read_all(self) -> dict[str, ChatSessionDetail]:
        if not self.history_path.exists():
            return {}
        raw = self.history_path.read_text(encoding="utf-8").strip()
        if not raw:
            return {}
        payload = json.loads(raw)
        return {
            sid: ChatSessionDetail.model_validate(item)
            for sid, item in payload.items()
        }

    def _write_all(self, sessions: dict[str, ChatSessionDetail]) -> None:
        serializable = {
            sid: session.model_dump(mode="json")
            for sid, session in sessions.items()
        }
        tmp_path = self.history_path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(serializable, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(tmp_path, self.history_path)

    def list_sessions(self) -> list[ChatSessionSummary]:
        """Return chat sessions ordered by most recently updated."""
        with self._lock:
            sessions = list(self._read_all().values())
        sessions.sort(key=lambda s: s.updated_at, reverse=True)
        return [
            ChatSessionSummary(**s.model_dump(exclude={"messages"}))
            for s in sessions
        ]

    def get_session(self, session_id: str) -> ChatSessionDetail | None:
        """Load a complete chat session with messages and sources."""
        with self._lock:
            return self._read_all().get(session_id)

    def append_exchange(
        self,
        *,
        session_id: str,
        user_query: str,
        assistant_content: str,
        sources: list[SourceChunk] | None = None,
        trace: RetrievalTrace | None = None,
        model: str | None = None,
        retrieval_ms: float | None = None,
        generation_ms: float | None = None,
    ) -> ChatSessionDetail:
        """Append a user/assistant exchange to an existing or newly created session."""
        now = datetime.now(UTC)
        user_msg = StoredChatMessage(
            id=f"u-{uuid.uuid4().hex[:10]}",
            role="user",
            content=user_query,
            created_at=now,
        )
        assistant_msg = StoredChatMessage(
            id=f"a-{uuid.uuid4().hex[:10]}",
            role="assistant",
            content=assistant_content,
            created_at=now,
            sources=sources or [],
            trace=trace,
            model=model,
            retrieval_ms=retrieval_ms,
            generation_ms=generation_ms,
        )

        with self._lock:
            sessions = self._read_all()
            existing = sessions.get(session_id)
            if existing is None:
                session = ChatSessionDetail(
                    session_id=session_id,
                    title=_derive_title(user_query),
                    message_count=2,
                    created_at=now,
                    updated_at=now,
                    messages=[user_msg, assistant_msg],
                )
            else:
                updated_messages = [*existing.messages, user_msg, assistant_msg]
                session = ChatSessionDetail(
                    session_id=session_id,
                    title=existing.title,
                    message_count=len(updated_messages),
                    created_at=existing.created_at,
                    updated_at=now,
                    messages=updated_messages,
                )
            sessions[session_id] = session
            self._write_all(sessions)
            return session

    def delete_session(self, session_id: str) -> bool:
        """Delete a chat session by ID, returning True if it existed."""
        with self._lock:
            sessions = self._read_all()
            removed = sessions.pop(session_id, None)
            if removed is not None:
                self._write_all(sessions)
                return True
            return False

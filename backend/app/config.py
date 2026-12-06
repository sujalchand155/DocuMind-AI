"""Application settings loaded strictly from backend/.env and environment variables."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent

SUPPORTED_GEMINI_MODELS: tuple[str, ...] = (
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemini-4-argon",
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-3.5-flash-lite",
    "gemini-3.1-pro-preview",
)


class Settings(BaseSettings):
    """Typed configuration for DocuMind AI backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Secrets (never logged or returned to clients)
    google_api_key: SecretStr | None = Field(default=None, alias="GOOGLE_API_KEY")

    # Gemini LLM configuration
    default_gemini_model: str = "gemini-3.8-flash"
    gemini_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    gemini_max_output_tokens: int = Field(default=2048, ge=128, le=8192)

    # Embeddings & Vector Store
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: str = "cpu"
    chroma_collection_name: str = "documind_documents"
    chroma_persist_dir: Path = Path("data/chroma_db")
    upload_dir: Path = Path("data/uploads")
    registry_path: Path = Path("data/document_registry.json")
    chat_history_path: Path = Path("data/chat_sessions.json")

    # RAG Defaults
    default_chunk_size: int = Field(default=1000, ge=100, le=8000)
    default_chunk_overlap: int = Field(default=200, ge=0, le=4000)
    default_top_k: int = Field(default=4, ge=1, le=20)
    max_upload_size_mb: int = Field(default=25, ge=1, le=200)

    # API & CORS
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> list[str]:
        if isinstance(value, list):
            return [str(v).strip().rstrip("/") for v in value if str(v).strip()]
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return ["http://localhost:3000"]
            if raw.startswith("["):
                parsed = json.loads(raw)
                return [str(v).strip().rstrip("/") for v in parsed if str(v).strip()]
            return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
        return ["http://localhost:3000"]

    def resolve_path(self, path: Path) -> Path:
        """Resolve relative paths against the backend root directory."""
        if path.is_absolute():
            return path
        return (BACKEND_DIR / path).resolve()

    @property
    def chroma_persist_path(self) -> Path:
        return self.resolve_path(self.chroma_persist_dir)

    @property
    def upload_path(self) -> Path:
        return self.resolve_path(self.upload_dir)

    @property
    def registry_file_path(self) -> Path:
        return self.resolve_path(self.registry_path)

    @property
    def chat_history_file_path(self) -> Path:
        return self.resolve_path(self.chat_history_path)

    @property
    def api_key_configured(self) -> bool:
        if self.google_api_key is None:
            return False
        raw = self.google_api_key.get_secret_value().strip()
        return bool(raw) and raw != "your_google_api_key_here"

    def ensure_directories(self) -> None:
        """Create local persistence directories if they do not exist."""
        self.chroma_persist_path.mkdir(parents=True, exist_ok=True)
        self.upload_path.mkdir(parents=True, exist_ok=True)
        self.registry_file_path.parent.mkdir(parents=True, exist_ok=True)
        self.chat_history_file_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings

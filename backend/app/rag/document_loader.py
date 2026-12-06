"""Document loading and text normalization for PDF, DOCX, and TXT files."""

from pathlib import Path
import re
from typing import Literal

from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader, TextLoader
from langchain_core.documents import Document

SUPPORTED_EXTENSIONS: dict[str, Literal["pdf", "docx", "txt"]] = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "txt",
}

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HYPHEN_BREAK_RE = re.compile(r"(\w)-\n(\w)")
_MULTI_SPACES_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINES_RE = re.compile(r"\n{3,}")


class DocumentLoadError(Exception):
    """Raised when a document cannot be parsed or contains no extractable text."""


def clean_text(raw_text: str) -> str:
    """Normalize extracted document text while preserving paragraph structure."""
    if not raw_text:
        return ""

    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS_RE.sub("", text)
    text = _HYPHEN_BREAK_RE.sub(r"\1\2", text)

    lines = [_MULTI_SPACES_RE.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = _MULTI_NEWLINES_RE.sub("\n\n", text)
    return text.strip()


def get_file_type(file_path: Path) -> Literal["pdf", "docx", "txt"]:
    """Validate and map a file extension to a canonical file type."""
    ext = file_path.suffix.lower()
    file_type = SUPPORTED_EXTENSIONS.get(ext)
    if file_type is None:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DocumentLoadError(
            f"Unsupported file extension '{ext or '<none>'}'. Supported types: {supported}"
        )
    return file_type


def load_document(
    file_path: Path,
    *,
    document_id: str,
    source_name: str | None = None,
) -> tuple[list[Document], int]:
    """Load, clean, and enrich a PDF, DOCX, or TXT document with page metadata.

    Returns a tuple of (cleaned_documents, page_count).
    """
    if not file_path.exists() or not file_path.is_file():
        raise DocumentLoadError(f"Document file not found: {file_path}")

    file_type = get_file_type(file_path)
    display_name = source_name or file_path.name

    try:
        if file_type == "pdf":
            loader = PyPDFLoader(str(file_path))
            raw_docs = loader.load()
        elif file_type == "docx":
            loader = Docx2txtLoader(str(file_path))
            raw_docs = loader.load()
        else:
            loader = TextLoader(str(file_path), encoding="utf-8", autodetect_encoding=True)
            raw_docs = loader.load()
    except Exception as exc:
        raise DocumentLoadError(f"Failed to parse '{display_name}': {exc}") from exc

    total_pages = max(len(raw_docs), 1)
    cleaned_docs: list[Document] = []

    for idx, doc in enumerate(raw_docs):
        cleaned = clean_text(doc.page_content)
        if not cleaned:
            continue

        raw_page = doc.metadata.get("page")
        if file_type == "pdf" and isinstance(raw_page, int):
            page_number = raw_page + 1
        else:
            page_number = idx + 1 if file_type == "pdf" else 1

        metadata = {
            "document_id": document_id,
            "source_name": display_name,
            "file_type": file_type,
            "page_number": page_number,
            "total_pages": total_pages,
        }
        cleaned_docs.append(Document(page_content=cleaned, metadata=metadata))

    if not cleaned_docs:
        raise DocumentLoadError(
            f"No extractable text found in '{display_name}'. Scanned image-only PDFs are not supported without OCR."
        )

    page_count = max(
        (int(doc.metadata.get("page_number", 1)) for doc in cleaned_docs),
        default=1,
    )
    return cleaned_docs, page_count

"""Unit tests for document loading and text cleaning."""

from pathlib import Path
import zipfile

import pytest

from app.rag.document_loader import DocumentLoadError, clean_text, load_document


def _build_minimal_pdf(text: str) -> bytes:
    """Create a minimal valid single-page PDF containing the given ASCII text."""
    stream_body = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        (
            f"4 0 obj << /Length {len(stream_body)} >>\nstream\n".encode("latin-1")
            + stream_body
            + b"\nendstream endobj\n"
        ),
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets: list[int] = []
    body = bytearray(header)
    for obj in objects:
        offsets.append(len(body))
        body.extend(obj)

    xref_pos = len(body)
    body.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for offset in offsets:
        body.extend(f"{offset:010d} 00000 n \n".encode("latin-1"))
    body.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(body)


def _build_minimal_docx(path: Path, text: str) -> None:
    """Create a minimal valid DOCX archive containing one paragraph."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body>"
        "</w:document>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document_xml)


def test_clean_text_normalizes_whitespace_and_hyphens() -> None:
    raw = "Docu-\nmind\x00   AI\r\n\r\n\r\nLine   two\t\there."
    assert clean_text(raw) == "Documind AI\n\nLine two here."


def test_load_txt_document(tmp_path: Path) -> None:
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("First paragraph.\n\n\nSecond   paragraph.", encoding="utf-8")

    docs, page_count = load_document(txt_file, document_id="doc-1", source_name="notes.txt")

    assert page_count == 1
    assert len(docs) == 1
    assert docs[0].page_content == "First paragraph.\n\nSecond paragraph."
    assert docs[0].metadata["document_id"] == "doc-1"
    assert docs[0].metadata["source_name"] == "notes.txt"
    assert docs[0].metadata["file_type"] == "txt"
    assert docs[0].metadata["page_number"] == 1


def test_load_pdf_document(tmp_path: Path) -> None:
    pdf_file = tmp_path / "sample.pdf"
    pdf_file.write_bytes(_build_minimal_pdf("Hello DocuMind PDF"))

    docs, page_count = load_document(pdf_file, document_id="doc-pdf", source_name="sample.pdf")

    assert page_count == 1
    assert len(docs) == 1
    assert "Hello DocuMind PDF" in docs[0].page_content
    assert docs[0].metadata["file_type"] == "pdf"
    assert docs[0].metadata["page_number"] == 1


def test_load_docx_document(tmp_path: Path) -> None:
    docx_file = tmp_path / "sample.docx"
    _build_minimal_docx(docx_file, "Hello DocuMind DOCX")

    docs, page_count = load_document(docx_file, document_id="doc-docx", source_name="sample.docx")

    assert page_count == 1
    assert len(docs) == 1
    assert "Hello DocuMind DOCX" in docs[0].page_content
    assert docs[0].metadata["file_type"] == "docx"


def test_load_unsupported_extension_raises(tmp_path: Path) -> None:
    csv_file = tmp_path / "bad.csv"
    csv_file.write_text("a,b\n1,2", encoding="utf-8")

    with pytest.raises(DocumentLoadError, match="Unsupported file extension"):
        load_document(csv_file, document_id="doc-bad")


def test_load_empty_txt_raises(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("   \n\n  ", encoding="utf-8")

    with pytest.raises(DocumentLoadError, match="No extractable text"):
        load_document(empty_file, document_id="doc-empty")

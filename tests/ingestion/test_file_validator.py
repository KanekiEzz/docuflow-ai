# import pytest

from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.file_validator import (
    create_document,
    validate_file,
)


def test_reject_empty_pdf(tmp_path):
    pdf = tmp_path / "empty.pdf"
    pdf.write_bytes(b"")

    result = validate_file(pdf)

    assert result.is_valid is False
    assert result.error_code == IngestionErrorCode.EMPTY_FILE
    assert result.file_size_bytes == 0


def test_reject_missing_file(tmp_path):
    pdf = tmp_path / "missing.pdf"

    result = validate_file(pdf)

    assert result.is_valid is False
    assert result.error_code == IngestionErrorCode.FILE_NOT_FOUND


def test_reject_unsupported_file_type(tmp_path):
    file = tmp_path / "invoice.txt"
    file.write_text("Invoice content")

    result = validate_file(file)

    assert result.is_valid is False
    assert result.error_code == IngestionErrorCode.UNSUPPORTED_FILE_TYPE


def test_reject_invalid_pdf_header(tmp_path):
    pdf = tmp_path / "invalid.pdf"
    pdf.write_bytes(b"NOT A PDF")

    result = validate_file(pdf)

    assert result.is_valid is False
    assert result.error_code == IngestionErrorCode.INVALID_PDF_HEADER


def test_reject_file_too_large(tmp_path):
    pdf = tmp_path / "large.pdf"
    pdf.write_bytes(b"%PDF-" + b"x" * 100)

    result = validate_file(pdf, max_size_bytes=50)

    assert result.is_valid is False
    assert result.error_code == IngestionErrorCode.FILE_TOO_LARGE


def test_accept_valid_pdf_header(tmp_path):
    pdf = tmp_path / "valid.pdf"
    pdf.write_bytes(b"%PDF-1.7\n")

    result = validate_file(pdf)

    assert result.is_valid is True
    assert result.error_code is None


def test_create_document_from_valid_file(tmp_path):
    pdf = tmp_path / "invoice.pdf"
    pdf.write_bytes(b"%PDF-1.7\n")

    document, result = create_document(pdf)

    assert result.is_valid is True
    assert document is not None
    assert document.filename == "invoice.pdf"
    assert document.file_size_bytes == len(b"%PDF-1.7\n")


def test_do_not_create_document_from_invalid_file(tmp_path):
    pdf = tmp_path / "empty.pdf"
    pdf.write_bytes(b"")

    document, result = create_document(pdf)

    assert document is None
    assert result.error_code == IngestionErrorCode.EMPTY_FILE


from types import SimpleNamespace

import pymupdf

from docuflow.ingestion import loader
from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.models.document import DocumentStatus


def create_pdf(path, text=None):
    pdf = pymupdf.open()
    page = pdf.new_page()

    if text:
        page.insert_text((50, 50), text)

    pdf.save(path)
    pdf.close()


def test_load_document_uses_embedded_text(tmp_path, monkeypatch):
    pdf_path = tmp_path / "invoice.pdf"
    create_pdf(pdf_path, "Invoice number: INV-001")

    def unexpected_ocr(*args, **kwargs):
        raise AssertionError("OCR should not run.")

    monkeypatch.setattr(loader, "perform_ocr", unexpected_ocr)

    result = loader.load_document(pdf_path)

    assert result.is_success is True
    assert result.used_ocr is False
    assert "INV-001" in result.text
    assert result.document.status == DocumentStatus.PARSED


def test_load_document_uses_ocr_fallback(tmp_path, monkeypatch):
    pdf_path = tmp_path / "scanned_invoice.pdf"
    create_pdf(pdf_path)

    fake_ocr_result = SimpleNamespace(
        is_success=True,
        text="Invoice number: INV-002",
        page_count=1,
        error_message=None,
    )

    monkeypatch.setattr(
        loader,
        "perform_ocr",
        lambda file_path: fake_ocr_result,
    )

    result = loader.load_document(pdf_path)

    assert result.is_success is True
    assert result.used_ocr is True
    assert "INV-002" in result.text
    assert result.document.status == DocumentStatus.PARSED


def test_load_document_handles_ocr_failure(tmp_path, monkeypatch):
    pdf_path = tmp_path / "scanned_invoice.pdf"
    create_pdf(pdf_path)

    fake_ocr_result = SimpleNamespace(
        is_success=False,
        text="",
        page_count=1,
        error_code=IngestionErrorCode.OCR_FAILED,
        error_message="OCR engine failed.",
    )

    monkeypatch.setattr(
        loader,
        "perform_ocr",
        lambda file_path: fake_ocr_result,
    )

    result = loader.load_document(pdf_path)

    assert result.is_success is False
    assert result.used_ocr is True
    assert result.error_code == IngestionErrorCode.OCR_FAILED
    assert result.document.status == DocumentStatus.FAILED

from types import SimpleNamespace

import pymupdf
import pytest

from docuflow.ingestion import loader
from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.ocr import OCRPageResult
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
        pages=[
            OCRPageResult(
                page_number=1,
                text="Invoice number: INV-002",
                average_confidence=0.95,
            )
        ],
    )

    received_arguments = {}

    def fake_ocr(file_path, **kwargs):
        received_arguments.update(kwargs)
        return fake_ocr_result

    monkeypatch.setattr(loader, "perform_ocr", fake_ocr)

    result = loader.load_document(pdf_path)

    assert result.is_success is True
    assert result.used_ocr is True
    assert "INV-002" in result.text
    assert received_arguments["page_numbers"] == [1]
    assert result.document.status == DocumentStatus.PARSED


def test_load_document_handles_mixed_text_and_scanned_pages(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "mixed_invoice.pdf"

    pdf = pymupdf.open()

    first_page = pdf.new_page()
    first_page.insert_text((50, 50), "Page 1: Embedded text")

    pdf.new_page()

    third_page = pdf.new_page()
    third_page.insert_text((50, 50), "Page 3: Embedded text")

    pdf.save(pdf_path)
    pdf.close()

    received_arguments = {}

    fake_ocr_result = SimpleNamespace(
        is_success=True,
        pages=[
            OCRPageResult(
                page_number=2,
                text="Page 2: OCR text",
                average_confidence=0.95,
            )
        ],
    )

    def fake_ocr(file_path, **kwargs):
        received_arguments.update(kwargs)
        return fake_ocr_result

    monkeypatch.setattr(loader, "perform_ocr", fake_ocr)

    result = loader.load_document(pdf_path)

    assert result.is_success is True
    assert result.used_ocr is True
    assert result.page_count == 3
    assert received_arguments["page_numbers"] == [2]

    assert result.text.index("Page 1") < result.text.index("Page 2")
    assert result.text.index("Page 2") < result.text.index("Page 3")

    assert result.document.status == DocumentStatus.PARSED


@pytest.mark.parametrize(
    ("confidence", "expected_status"),
    [
        (0.95, DocumentStatus.PARSED),
        (0.89, DocumentStatus.NEEDS_REVIEW),
        (None, DocumentStatus.NEEDS_REVIEW),
    ],
)
def test_load_document_uses_ocr_confidence_for_review(
    tmp_path,
    monkeypatch,
    confidence,
    expected_status,
):
    pdf_path = tmp_path / "scanned_invoice.pdf"
    create_pdf(pdf_path)

    fake_ocr_result = SimpleNamespace(
        is_success=True,
        pages=[
            OCRPageResult(
                page_number=1,
                text="Invoice number: INV-003",
                average_confidence=confidence,
            )
        ],
    )
    monkeypatch.setattr(
        loader,
        "perform_ocr",
        lambda file_path, **kwargs: fake_ocr_result,
    )

    result = loader.load_document(pdf_path)

    assert result.document.status == expected_status
    assert result.ocr_pages[0].page_number == 1
    assert result.ocr_pages[0].average_confidence == confidence


def test_load_document_reviews_mixed_pdf_for_low_confidence_ocr_page(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "mixed_low_confidence.pdf"
    pdf = pymupdf.open()
    text_page = pdf.new_page()
    text_page.insert_text((50, 50), "Embedded text on page 1")
    pdf.new_page()
    pdf.save(pdf_path)
    pdf.close()

    fake_ocr_result = SimpleNamespace(
        is_success=True,
        pages=[
            OCRPageResult(
                page_number=2,
                text="OCR text on page 2",
                average_confidence=0.75,
            )
        ],
    )
    monkeypatch.setattr(
        loader,
        "perform_ocr",
        lambda file_path, **kwargs: fake_ocr_result,
    )

    result = loader.load_document(pdf_path)

    assert result.document.status == DocumentStatus.NEEDS_REVIEW
    assert result.ocr_pages[0].page_number == 2
    assert result.ocr_pages[0].average_confidence == 0.75
    assert "Embedded text on page 1" in result.text
    assert "OCR text on page 2" in result.text


def test_load_document_handles_ocr_failure(tmp_path, monkeypatch):
    pdf_path = tmp_path / "scanned_invoice.pdf"
    create_pdf(pdf_path)

    fake_ocr_result = SimpleNamespace(
        is_success=False,
        error_code=IngestionErrorCode.OCR_FAILED,
        error_message="OCR engine failed.",
    )

    monkeypatch.setattr(
        loader,
        "perform_ocr",
        lambda file_path, **kwargs: fake_ocr_result,
    )

    result = loader.load_document(pdf_path)

    assert result.is_success is False
    assert result.used_ocr is True
    assert result.error_code == IngestionErrorCode.OCR_FAILED
    assert result.document.status == DocumentStatus.FAILED

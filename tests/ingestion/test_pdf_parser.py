import pymupdf

from docuflow.config.settings import settings
from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.pdf_parser import parse_pdf


def create_pdf(path, text=None):
    pdf = pymupdf.open()
    page = pdf.new_page()

    if text:
        page.insert_text((72, 72), text)

    pdf.save(path)
    pdf.close()


def test_extract_text_from_valid_pdf(tmp_path):
    pdf_path = tmp_path / "invoice.pdf"
    create_pdf(pdf_path, "Invoice Number: INV-001")

    result = parse_pdf(pdf_path)

    assert result.is_success is True
    assert "INV-001" in result.text
    assert result.page_count == 1
    assert result.needs_ocr is False


def test_detect_scanned_pdf(tmp_path):
    pdf_path = tmp_path / "scanned.pdf"
    create_pdf(pdf_path)

    result = parse_pdf(pdf_path)

    assert result.is_success is True
    assert result.text == ""
    assert result.needs_ocr is True


def test_reject_corrupted_pdf(tmp_path):
    pdf_path = tmp_path / "corrupted.pdf"
    pdf_path.write_bytes(b"%PDF-1.7\nThis is not a valid PDF")

    result = parse_pdf(pdf_path)

    assert result.is_success is False
    assert result.error_code == IngestionErrorCode.PDF_PARSE_ERROR


def test_reject_encrypted_pdf(tmp_path):
    pdf_path = tmp_path / "encrypted.pdf"

    pdf = pymupdf.open()
    pdf.new_page()
    pdf.save(
        pdf_path,
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner-password",
        user_pw="user-password",
    )
    pdf.close()

    result = parse_pdf(pdf_path)

    assert result.is_success is False
    assert result.error_code == IngestionErrorCode.PDF_ENCRYPTED


def test_reject_missing_pdf(tmp_path):
    pdf_path = tmp_path / "missing.pdf"

    result = parse_pdf(pdf_path)

    assert result.is_success is False
    assert result.error_code == IngestionErrorCode.FILE_NOT_FOUND


def test_detect_mixed_text_and_scanned_pages(tmp_path):
    pdf_path = tmp_path / "mixed.pdf"

    pdf = pymupdf.open()

    text_page = pdf.new_page()
    text_page.insert_text((72, 72), "Invoice number: INV-001")

    pdf.new_page()

    pdf.save(pdf_path)
    pdf.close()

    result = parse_pdf(pdf_path)

    assert result.is_success is True
    assert result.page_count == 2
    assert result.needs_ocr is True

    assert result.pages[0].page_number == 1
    assert "INV-001" in result.pages[0].text
    assert result.pages[0].needs_ocr is False

    assert result.pages[1].page_number == 2
    assert result.pages[1].text == ""
    assert result.pages[1].needs_ocr is True


def test_reject_pdf_exceeding_configured_page_count(tmp_path, monkeypatch):
    pdf_path = tmp_path / "too_many_pages.pdf"
    pdf = pymupdf.open()
    for _ in range(3):
        pdf.new_page()
    pdf.save(pdf_path)
    pdf.close()
    monkeypatch.setattr(settings, "max_pdf_pages", 2)

    result = parse_pdf(pdf_path)

    assert result.is_success is False
    assert result.error_code == IngestionErrorCode.PDF_TOO_MANY_PAGES


def test_accept_pdf_at_configured_page_count_boundary(tmp_path, monkeypatch):
    pdf_path = tmp_path / "page_count_boundary.pdf"
    create_pdf(pdf_path, "Page within limit")
    monkeypatch.setattr(settings, "max_pdf_pages", 1)

    result = parse_pdf(pdf_path)

    assert result.is_success is True
    assert result.page_count == 1


def test_reject_pdf_with_excessive_page_dimensions(tmp_path, monkeypatch):
    pdf_path = tmp_path / "oversized_page.pdf"
    pdf = pymupdf.open()
    pdf.new_page(width=73, height=72)
    pdf.save(pdf_path)
    pdf.close()
    monkeypatch.setattr(settings, "max_pdf_page_dimension_points", 72)

    result = parse_pdf(pdf_path)

    assert result.is_success is False
    assert result.error_code == IngestionErrorCode.PDF_PAGE_DIMENSION_LIMIT_EXCEEDED


def test_accept_pdf_at_page_dimension_boundary(tmp_path, monkeypatch):
    pdf_path = tmp_path / "page_dimension_boundary.pdf"
    pdf = pymupdf.open()
    pdf.new_page(width=72, height=72)
    pdf.save(pdf_path)
    pdf.close()
    monkeypatch.setattr(settings, "max_pdf_page_dimension_points", 72)

    result = parse_pdf(pdf_path)

    assert result.is_success is True

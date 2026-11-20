
import pymupdf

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

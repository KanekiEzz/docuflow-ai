from docuflow.ingestion import loader
from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.loader import IngestionResult, load_documents


def test_load_documents_processes_all_pdfs(tmp_path, monkeypatch):
    # Create three dummy PDF filenames.
    for name in ["invoice_001.pdf", "invoice_002.pdf", "invoice_003.pdf"]:
        (tmp_path / name).touch()

    # This fake avoids running real OCR during the batch test.
    processed_files = []

    def fake_load_document(file_path):
        processed_files.append(file_path.name)

        return IngestionResult(is_success=True)

    monkeypatch.setattr(loader, "load_document", fake_load_document)

    result = load_documents(tmp_path)

    assert result.is_success is True
    assert result.total_count == 3
    assert result.successful_count == 3
    assert result.failed_count == 0
    assert [item.filename for item in result.results] == [
        "invoice_001.pdf",
        "invoice_002.pdf",
        "invoice_003.pdf",
    ]
    assert processed_files == [
        "invoice_001.pdf",
        "invoice_002.pdf",
        "invoice_003.pdf",
    ]


def test_load_documents_continues_after_failure(tmp_path, monkeypatch):
    for name in ["invoice_001.pdf", "invoice_002.pdf"]:
        (tmp_path / name).touch()

    def fake_load_document(file_path):
        if file_path.name == "invoice_001.pdf":
            return IngestionResult(
                is_success=False,
                error_message="Test failure",
            )

        return IngestionResult(is_success=True)

    monkeypatch.setattr(loader, "load_document", fake_load_document)

    result = load_documents(tmp_path)

    assert result.is_success is False
    assert result.total_count == 2
    assert result.successful_count == 1
    assert result.failed_count == 1
    assert [item.filename for item in result.results] == [
        "invoice_001.pdf",
        "invoice_002.pdf",
    ]


def test_load_documents_preserves_filename_and_continues_after_exception(
    tmp_path,
    monkeypatch,
):
    for name in ["invoice_001.pdf", "invoice_002.pdf"]:
        (tmp_path / name).touch()

    def fake_load_document(file_path):
        if file_path.name == "invoice_001.pdf":
            raise RuntimeError("Unexpected parser failure")

        return IngestionResult(is_success=True)

    monkeypatch.setattr(loader, "load_document", fake_load_document)

    result = load_documents(tmp_path)

    assert result.is_success is False
    assert result.failed_count == 1
    assert result.successful_count == 1
    assert result.results[0].filename == "invoice_001.pdf"
    assert result.results[0].is_success is False
    assert result.results[0].error_code == IngestionErrorCode.DOCUMENT_PROCESSING_FAILED
    assert "Unexpected parser failure" in result.results[0].error_message
    assert result.results[1].filename == "invoice_002.pdf"


def test_load_documents_rejects_empty_directory(tmp_path):
    result = load_documents(tmp_path)

    assert result.is_success is False
    assert result.total_count == 0
    assert result.error_message == "No PDF files found in the directory."


def test_load_document_preserves_filename_when_validation_fails(tmp_path):
    pdf_path = tmp_path / "empty_invoice.pdf"
    pdf_path.touch()

    result = loader.load_document(pdf_path)

    assert result.is_success is False
    assert result.filename == "empty_invoice.pdf"
    assert result.document is None
    assert result.error_code == IngestionErrorCode.EMPTY_FILE

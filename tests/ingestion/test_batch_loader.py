
from docuflow.ingestion import loader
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


def test_load_documents_rejects_empty_directory(tmp_path):
    result = load_documents(tmp_path)

    assert result.is_success is False
    assert result.total_count == 0
    assert result.error_message == "No PDF files found in the directory."

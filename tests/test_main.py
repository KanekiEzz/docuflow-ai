import tempfile
from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

from docuflow import main


def create_pdf_bytes(path):
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((50, 50), "Invoice number: INV-API-001")
    pdf.save(path)
    pdf.close()
    return path.read_bytes()


def test_health_endpoint_is_available_without_starting_a_server():
    with TestClient(main.app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ingestion_endpoint_processes_pdf_and_removes_temporary_file(
    tmp_path,
    monkeypatch,
):
    request_pdf = tmp_path / "request.pdf"
    payload = create_pdf_bytes(request_pdf)
    temporary_paths = []

    real_loader = main.load_document

    def recording_loader(path):
        temporary_paths.append(Path(path))
        return real_loader(path)

    monkeypatch.setattr(main, "load_document", recording_loader)

    with TestClient(main.app) as client:
        response = client.post(
            "/documents/ingest",
            params={"filename": "invoice.pdf"},
            content=payload,
            headers={"content-type": "application/pdf"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["is_success"] is True
    assert body["filename"] == "invoice.pdf"
    assert body["document_status"] == "parsed"
    assert "INV-API-001" in body["text"]
    assert "file_path" not in body
    assert len(temporary_paths) == 1
    assert not temporary_paths[0].exists()


def test_ingestion_endpoint_rejects_non_pdf_filename():
    with TestClient(main.app) as client:
        response = client.post(
            "/documents/ingest",
            params={"filename": "invoice.txt"},
            content=b"not a pdf",
        )

    assert response.status_code == 422


def test_ingestion_endpoint_rejects_oversized_stream_and_cleans_temp_file(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(main, "DEFAULT_MAX_FILE_SIZE_BYTES", 5)

    with TestClient(main.app) as client:
        response = client.post(
            "/documents/ingest",
            params={"filename": "invoice.pdf"},
            content=b"%PDF-1.7 data",
        )

        assert response.status_code == 413
        assert list(tmp_path.iterdir()) == []

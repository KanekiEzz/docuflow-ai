
import tempfile
from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

from docuflow import main
from docuflow.ingestion.loader import IngestionResult
from docuflow.models.document import Document, DocumentStatus
from docuflow.pipeline.results import (
    InvoicePipelineResult,
    InvoiceProcessingStatus,
)


def create_pdf_bytes(path):
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((50, 50), "Invoice number: INV-API-001")
    pdf.save(path)
    pdf.close()
    return path.read_bytes()


def make_pipeline_result(
    file_path: str,
    status: InvoiceProcessingStatus,
) -> InvoicePipelineResult:
    document_status = (
        DocumentStatus.NEEDS_REVIEW
        if status == InvoiceProcessingStatus.NEEDS_REVIEW
        else DocumentStatus.PARSED
    )

    return InvoicePipelineResult(
        status=status,
        ingestion=IngestionResult(
            is_success=True,
            filename="invoice.pdf",
            document=Document(
                filename="invoice.pdf",
                file_path=Path(file_path),
                status=document_status,
            ),
            text="Invoice number: INV-API-001",
            page_count=1,
        ),
    )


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


def test_processing_endpoint_processes_invoice_without_review(
    tmp_path,
    monkeypatch,
):
    request_pdf = tmp_path / "request.pdf"
    payload = create_pdf_bytes(request_pdf)
    temporary_paths = []

    def fake_process_invoice(file_path):
        temporary_paths.append(Path(file_path))
        return make_pipeline_result(
            file_path,
            InvoiceProcessingStatus.VALID,
        )

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        fake_process_invoice,
    )

    with TestClient(main.app) as client:
        response = client.post(
            "/documents/process",
            params={"filename": "invoice.pdf"},
            content=payload,
            headers={"content-type": "application/pdf"},
        )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "valid"
    assert body["review_required"] is False
    assert body["review"] is None
    assert body["review_decision"] is None
    assert body["result"]["ingestion"]["is_success"] is True

    assert len(temporary_paths) == 1
    assert not temporary_paths[0].exists()
    assert str(temporary_paths[0]) not in response.text
    assert "file_path" not in response.text


def test_processing_endpoint_pauses_for_human_review(
    tmp_path,
    monkeypatch,
):
    request_pdf = tmp_path / "request.pdf"
    payload = create_pdf_bytes(request_pdf)
    temporary_paths = []

    def fake_process_invoice(file_path):
        temporary_paths.append(Path(file_path))
        return make_pipeline_result(
            file_path,
            InvoiceProcessingStatus.NEEDS_REVIEW,
        )

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        fake_process_invoice,
    )

    with TestClient(main.app) as client:
        response = client.post(
            "/documents/process",
            params={"filename": "invoice.pdf"},
            content=payload,
            headers={"content-type": "application/pdf"},
        )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "needs_review"
    assert body["review_required"] is True
    assert body["review"]["type"] == "invoice_review"
    assert body["review"]["message"]
    assert body["review"]["invoice_result"]["status"] == "needs_review"

    assert "file_path" not in response.text
    assert str(temporary_paths[0]) not in response.text
    assert len(temporary_paths) == 1
    assert not temporary_paths[0].exists()


def test_review_endpoint_resumes_paused_workflow(
    tmp_path,
    monkeypatch,
):
    request_pdf = tmp_path / "request.pdf"
    payload = create_pdf_bytes(request_pdf)

    def fake_process_invoice(file_path):
        return make_pipeline_result(
            file_path,
            InvoiceProcessingStatus.NEEDS_REVIEW,
        )

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        fake_process_invoice,
    )

    with TestClient(main.app) as client:
        process_response = client.post(
            "/documents/process",
            params={"filename": "invoice.pdf"},
            content=payload,
            headers={"content-type": "application/pdf"},
        )

        assert process_response.status_code == 200
        process_body = process_response.json()

        assert process_body["review_required"] is True
        thread_id = process_body["thread_id"]

        review_response = client.post(
            f"/documents/reviews/{thread_id}",
            json={
                "decision": "approved",
                "feedback": "Invoice reviewed and approved.",
            },
        )

    assert review_response.status_code == 200
    body = review_response.json()

    assert body["thread_id"] == thread_id
    assert body["status"] == "needs_review"
    assert body["review_required"] is False
    assert body["review"] is None
    assert body["review_decision"] == "approved"
    assert "file_path" not in review_response.text


def test_review_endpoint_returns_404_for_unknown_workflow():
    with TestClient(main.app) as client:
        response = client.post(
            "/documents/reviews/unknown-thread-id",
            json={
                "decision": "approved",
                "feedback": "Reviewed.",
            },
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Workflow not found."


def test_review_endpoint_rejects_workflow_not_waiting_for_review(
    tmp_path,
    monkeypatch,
):
    request_pdf = tmp_path / "request.pdf"
    payload = create_pdf_bytes(request_pdf)

    def fake_process_invoice(file_path):
        return make_pipeline_result(
            file_path,
            InvoiceProcessingStatus.VALID,
        )

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        fake_process_invoice,
    )

    with TestClient(main.app) as client:
        process_response = client.post(
            "/documents/process",
            params={"filename": "invoice.pdf"},
            content=payload,
            headers={"content-type": "application/pdf"},
        )

        assert process_response.status_code == 200
        thread_id = process_response.json()["thread_id"]

        response = client.post(
            f"/documents/reviews/{thread_id}",
            json={"decision": "approved"},
        )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Workflow is not waiting for human review."
    )


def test_review_endpoint_rejects_invalid_decision():
    with TestClient(main.app) as client:
        response = client.post(
            "/documents/reviews/any-thread-id",
            json={"decision": "maybe"},
        )

    assert response.status_code == 422


def test_review_endpoint_rejects_duplicate_review(
    tmp_path,
    monkeypatch,
):
    request_pdf = tmp_path / "request.pdf"
    payload = create_pdf_bytes(request_pdf)

    def fake_process_invoice(file_path):
        return make_pipeline_result(
            file_path,
            InvoiceProcessingStatus.NEEDS_REVIEW,
        )

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        fake_process_invoice,
    )

    with TestClient(main.app) as client:
        process_response = client.post(
            "/documents/process",
            params={"filename": "invoice.pdf"},
            content=payload,
            headers={"content-type": "application/pdf"},
        )

        assert process_response.status_code == 200
        thread_id = process_response.json()["thread_id"]

        first_review = client.post(
            f"/documents/reviews/{thread_id}",
            json={
                "decision": "approved",
                "feedback": "First review.",
            },
        )

        assert first_review.status_code == 200

        second_review = client.post(
            f"/documents/reviews/{thread_id}",
            json={
                "decision": "rejected",
                "feedback": "Second review.",
            },
        )

    assert second_review.status_code == 409
    assert second_review.json()["detail"] == (
        "Workflow is not waiting for human review."
    )

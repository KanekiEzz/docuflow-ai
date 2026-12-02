import tempfile
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from docuflow import main
from docuflow.ingestion.loader import IngestionResult
from docuflow.models.document import Document, DocumentStatus
from docuflow.pipeline.results import (
    InvoicePipelineResult,
    InvoiceProcessingStatus,
)


@pytest.fixture
def client():
    test_app = main.create_app(
        checkpointer_factory=InMemorySaver,
    )

    with TestClient(test_app) as test_client:
        yield test_client


def create_pdf_bytes(path: Path) -> bytes:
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


def test_health_endpoint_is_available(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ingestion_endpoint_processes_pdf_and_removes_temporary_file(
    client,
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

    response = client.post(
        "/documents/ingest",
        files={
            "file": (
                "invoice.pdf",
                payload,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200
    body = response.json()

    assert body["is_success"] is True
    assert body["filename"] == "invoice.pdf"
    assert body["document_status"] == "parsed"
    assert "INV-API-001" in body["text"]
    assert "file_path" not in response.text
    assert len(temporary_paths) == 1
    assert not temporary_paths[0].exists()


def test_ingestion_endpoint_rejects_non_pdf_filename(client):
    response = client.post(
        "/documents/ingest",
        files={
            "file": (
                "invoice.txt",
                b"Invoice number: INV-API-001",
                "text/plain",
            )
        },
    )

    assert response.status_code == 422


def test_ingestion_endpoint_rejects_oversized_stream_and_cleans_temp_file(
    client,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(main.settings, "max_upload_size_mb", 1)

    response = client.post(
        "/documents/ingest",
        files={
            "file": (
                "invoice.pdf",
                b"x" * (1024 * 1024 + 1),
                "application/pdf",
            )
        },
    )

    assert response.status_code == 413
    assert list(tmp_path.iterdir()) == []


def test_processing_endpoint_processes_invoice_without_review(
    client,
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

    response = client.post(
        "/documents/process",
        params={"thread_id": "valid-invoice"},
        files={
            "file": (
                "invoice.pdf",
                payload,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "valid"
    assert body["thread_id"] == "valid-invoice"
    assert body["review_pending"] is False
    assert body["result"]["ingestion"]["is_success"] is True

    assert len(temporary_paths) == 1
    assert not temporary_paths[0].exists()
    assert str(temporary_paths[0]) not in response.text
    assert "file_path" not in response.text


def test_processing_endpoint_pauses_for_human_review(
    client,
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

    response = client.post(
        "/documents/process",
        params={"thread_id": "review-invoice"},
        files={
            "file": (
                "invoice.pdf",
                payload,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "needs_review"
    assert body["thread_id"] == "review-invoice"
    assert body["review_pending"] is True

    assert "file_path" not in response.text
    assert str(temporary_paths[0]) not in response.text
    assert len(temporary_paths) == 1
    assert not temporary_paths[0].exists()


def test_review_endpoint_resumes_paused_workflow(
    client,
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

    process_response = client.post(
        "/documents/process",
        params={"thread_id": "resumable-invoice"},
        files={
            "file": (
                "invoice.pdf",
                payload,
                "application/pdf",
            )
        },
    )

    assert process_response.status_code == 200
    process_body = process_response.json()

    assert process_body["review_pending"] is True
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
    assert body["review_pending"] is False
    assert "file_path" not in review_response.text


def test_review_endpoint_returns_404_for_unknown_workflow(client):
    response = client.post(
        "/documents/reviews/unknown-thread-id",
        json={
            "decision": "approved",
            "feedback": "Reviewed.",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Workflow thread not found."


def test_review_endpoint_rejects_workflow_not_waiting_for_review(
    client,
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

    process_response = client.post(
        "/documents/process",
        params={"thread_id": "valid-invoice"},
        files={
            "file": (
                "invoice.pdf",
                payload,
                "application/pdf",
            )
        },
    )

    assert process_response.status_code == 200
    thread_id = process_response.json()["thread_id"]

    response = client.post(
        f"/documents/reviews/{thread_id}",
        json={"decision": "approved"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == ("Workflow is not waiting for human review.")


def test_review_endpoint_rejects_invalid_decision(client):
    response = client.post(
        "/documents/reviews/any-thread-id",
        json={"decision": "maybe"},
    )

    assert response.status_code == 422


def test_review_endpoint_rejects_duplicate_review(
    client,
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

    process_response = client.post(
        "/documents/process",
        params={"thread_id": "duplicate-review-invoice"},
        files={
            "file": (
                "invoice.pdf",
                payload,
                "application/pdf",
            )
        },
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

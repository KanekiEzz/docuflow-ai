import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from docuflow import main
from docuflow.pipeline.results import (
    InvoicePipelineResult,
    InvoiceProcessingStatus,
)

pytestmark = pytest.mark.skipif(
    os.getenv("DOCUFLOW_RUN_POSTGRES_INTEGRATION") != "1",
    reason="PostgreSQL integration tests are opt-in.",
)


def test_human_review_checkpoint_survives_application_restart(monkeypatch):
    """
    Verify that a pending human-review workflow survives an application restart.

    The first application creates the checkpoint using PostgreSQL.
    The second application resumes the same workflow using the same database.
    """

    processing_calls = []

    expected_result = InvoicePipelineResult(
        status=InvoiceProcessingStatus.NEEDS_REVIEW,
    )

    def fake_process_invoice(file_path):
        processing_calls.append(file_path)
        return expected_result

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        fake_process_invoice,
    )

    thread_id = f"postgres-restart-{uuid4().hex}"

    upload = {
        "file": (
            "invoice.pdf",
            b"%PDF-1.4 fake integration test PDF",
            "application/pdf",
        )
    }

    # ---------------------------------------------------------
    # 1. Start the first application using the real PostgresSaver.
    # ---------------------------------------------------------
    with TestClient(main.create_app()) as first_client:
        process_response = first_client.post(
            "/documents/process",
            params={"thread_id": thread_id},
            files=upload,
        )

        assert process_response.status_code == 200

        process_data = process_response.json()

        assert process_data["thread_id"] == thread_id
        assert process_data["status"] == "needs_review"
        assert process_data["review_pending"] is True

        assert len(processing_calls) == 1

    # First application is now shut down.
    # Its PostgreSQL connection pool has been closed.

    # ---------------------------------------------------------
    # 2. Start a NEW application with a NEW PostgresSaver.
    # ---------------------------------------------------------
    with TestClient(main.create_app()) as second_client:
        review_response = second_client.post(
            f"/documents/reviews/{thread_id}",
            json={
                "decision": "approved",
                "feedback": "Reviewed after application restart.",
            },
        )

        assert review_response.status_code == 200

        review_data = review_response.json()

        assert review_data["thread_id"] == thread_id
        assert review_data["status"] == "needs_review"
        assert review_data["review_pending"] is False

    # ---------------------------------------------------------
    # 3. Verify that processing was NOT executed again.
    # ---------------------------------------------------------
    assert len(processing_calls) == 1


def test_postgres_workflows_keep_thread_state_isolated(monkeypatch):
    processing_calls = []

    expected_result = InvoicePipelineResult(
        status=InvoiceProcessingStatus.NEEDS_REVIEW,
    )

    def fake_process_invoice(file_path):
        processing_calls.append(file_path)
        return expected_result

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        fake_process_invoice,
    )

    first_thread_id = f"isolation-first-{uuid4().hex}"
    second_thread_id = f"isolation-second-{uuid4().hex}"

    def upload_file():
        return {
            "file": (
                "invoice.pdf",
                b"%PDF-1.4 fake integration test PDF",
                "application/pdf",
            )
        }

    with TestClient(main.create_app()) as client:
        # Start two independent workflows.
        for thread_id in (first_thread_id, second_thread_id):
            response = client.post(
                "/documents/process",
                params={"thread_id": thread_id},
                files=upload_file(),
            )

            assert response.status_code == 200
            assert response.json()["review_pending"] is True

        assert len(processing_calls) == 2

        # Approve only the first workflow.
        review_response = client.post(
            f"/documents/reviews/{first_thread_id}",
            json={
                "decision": "approved",
                "feedback": "First workflow approved.",
            },
        )

        assert review_response.status_code == 200
        assert review_response.json()["review_pending"] is False

        # Read the second workflow's checkpoint.
        workflow = client.app.state.invoice_workflow
        second_snapshot = workflow.get_state(
            {
                "configurable": {
                    "thread_id": second_thread_id,
                }
            }
        )

        # The second workflow must still be waiting for review.
        assert second_snapshot.values["review_pending"] is True
        assert "review_decision" not in second_snapshot.values
        assert "human_review" in second_snapshot.next

        # Processing must not have run again.
        assert len(processing_calls) == 2

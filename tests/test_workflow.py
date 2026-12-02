import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from docuflow.graph.workflow import build_invoice_workflow
from docuflow.pipeline.results import (
    InvoicePipelineResult,
    InvoiceProcessingStatus,
)

invoice_workflow = build_invoice_workflow(
    checkpointer=InMemorySaver(),
)


def make_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def test_invoice_workflow_invokes_core_pipeline(monkeypatch):
    expected_result = InvoicePipelineResult(
        status=InvoiceProcessingStatus.VALID,
    )
    calls = []

    def fake_process_invoice(file_path):
        calls.append(file_path)
        return expected_result

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        fake_process_invoice,
    )

    final_state = invoice_workflow.invoke(
        {"file_path": "fake_invoice.pdf"},
        config=make_config("pipeline-test"),
    )

    assert calls == ["fake_invoice.pdf"]
    assert final_state["file_path"] == "fake_invoice.pdf"
    assert final_state["result"] == expected_result
    assert final_state["result"].status == InvoiceProcessingStatus.VALID


@pytest.mark.parametrize(
    "status",
    [
        InvoiceProcessingStatus.VALID,
        InvoiceProcessingStatus.INVALID,
        InvoiceProcessingStatus.FAILED,
    ],
)
def test_invoice_workflow_ends_without_review(monkeypatch, status):
    expected_result = InvoicePipelineResult(status=status)

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        lambda file_path: expected_result,
    )

    final_state = invoice_workflow.invoke(
        {"file_path": "fake_invoice.pdf"},
        config=make_config(f"no-review-{status.value}"),
    )

    assert final_state["result"].status == status
    assert "review_pending" not in final_state
    assert "review_decision" not in final_state


def test_invoice_workflow_pauses_for_human_review(monkeypatch):
    expected_result = InvoicePipelineResult(
        status=InvoiceProcessingStatus.NEEDS_REVIEW,
    )

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        lambda file_path: expected_result,
    )

    config = make_config("human-review-pause-test")

    paused_state = invoice_workflow.invoke(
        {"file_path": "fake_invoice.pdf"},
        config=config,
    )

    assert paused_state["result"].status == InvoiceProcessingStatus.NEEDS_REVIEW
    assert paused_state["review_pending"] is True
    assert "__interrupt__" in paused_state

    interrupt_payload = paused_state["__interrupt__"][0].value

    assert interrupt_payload["type"] == "invoice_review"
    # assert interrupt_payload["file_path"] == "fake_invoice.pdf"
    # assert interrupt_payload["type"] == "invoice_review"
    assert "file_path" not in interrupt_payload
    assert interrupt_payload["invoice_result"]["status"] == "needs_review"
    assert (
        interrupt_payload["invoice_result"]["status"]
        == InvoiceProcessingStatus.NEEDS_REVIEW.value
    )


@pytest.mark.parametrize("decision", ["approved", "rejected"])
def test_invoice_workflow_resumes_after_human_review(monkeypatch, decision):
    expected_result = InvoicePipelineResult(
        status=InvoiceProcessingStatus.NEEDS_REVIEW,
    )

    monkeypatch.setattr(
        "docuflow.nodes.process_invoice.process_invoice",
        lambda file_path: expected_result,
    )

    config = make_config(f"human-review-{decision}")

    paused_state = invoice_workflow.invoke(
        {"file_path": "fake_invoice.pdf"},
        config=config,
    )

    assert "__interrupt__" in paused_state

    final_state = invoice_workflow.invoke(
        Command(
            resume={
                "decision": decision,
                "feedback": "Reviewed by a human.",
            }
        ),
        config=config,
    )

    assert final_state["review_pending"] is False
    assert final_state["review_decision"] == decision
    assert final_state["review_feedback"] == "Reviewed by a human."

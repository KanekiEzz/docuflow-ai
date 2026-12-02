from docuflow.graph.state import InvoiceWorkflowState
from langgraph.types import interrupt


def human_review_node(state: InvoiceWorkflowState) -> dict:
    """Pause the workflow until a human reviews the invoice."""
    result = state.get("result")

    if result is None:
        raise ValueError("Cannot review an invoice without a processing result.")

    review_response = interrupt(
        {
            "type": "invoice_review",
            "file_path": state["file_path"],
            "invoice_result": result.model_dump(mode="json"),
            "message": "Review this invoice and approve or reject it.",
        }
    )

    if not isinstance(review_response, dict):
        raise ValueError("Human review response must be a dictionary.")

    decision = review_response.get("decision")

    if decision not in {"approved", "rejected"}:
        raise ValueError("Review decision must be 'approved' or 'rejected'.")

    feedback = review_response.get("feedback", "")

    if not isinstance(feedback, str):
        raise ValueError("Review feedback must be a string.")

    return {
        "review_pending": False,
        "review_decision": decision,
        "review_feedback": feedback.strip(),
    }

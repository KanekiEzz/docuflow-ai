from docuflow.graph.state import InvoiceWorkflowState


def review_pending_node(state: InvoiceWorkflowState) -> dict:
    """Mark an invoice as waiting for human review."""

    return {"review_pending": True}

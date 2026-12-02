from typing import Literal

from docuflow.graph.state import InvoiceWorkflowState
from docuflow.pipeline.results import InvoiceProcessingStatus


def route_invoice_result(
    state: InvoiceWorkflowState,
) -> Literal["review_pending", "end"]:
    result = state.get("result")

    if result is None:
        raise ValueError("Workflow state has no invoice processing result.")

    if result.status == InvoiceProcessingStatus.NEEDS_REVIEW:
        return "review_pending"

    return "end"

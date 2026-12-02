
from docuflow.graph.state import InvoiceWorkflowState
from docuflow.pipeline.invoice_pipeline import process_invoice


def process_invoice_node(
    state: InvoiceWorkflowState,
) -> dict:
    """Run the existing invoice pipeline and update workflow state."""

    result = process_invoice(state["file_path"])

    return {"result": result}

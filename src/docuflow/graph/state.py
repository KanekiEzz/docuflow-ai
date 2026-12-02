from typing import Literal, NotRequired, TypedDict

from docuflow.pipeline.results import InvoicePipelineResult


class InvoiceWorkflowState(TypedDict):
    file_path: str
    result: NotRequired[InvoicePipelineResult]
    review_pending: NotRequired[bool]
    review_decision: NotRequired[Literal["approved", "rejected"]]
    review_feedback: NotRequired[str]

import asyncio
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from langgraph.types import Command
from pydantic import BaseModel, Field

from docuflow.graph.workflow import invoice_workflow
from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.file_validator import DEFAULT_MAX_FILE_SIZE_BYTES
from docuflow.ingestion.loader import load_document
from docuflow.ingestion.ocr import OCRPageResult
from docuflow.models.document import DocumentStatus
from docuflow.pipeline.results import (
    InvoicePipelineResult,
    InvoiceProcessingStatus,
)


class DocumentIngestionResponse(BaseModel):
    is_success: bool
    filename: str
    document_status: DocumentStatus | None = None
    text: str = ""
    page_count: int = 0
    used_ocr: bool = False
    ocr_pages: list[OCRPageResult] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    error_code: IngestionErrorCode | None = None
    error_message: str | None = None


class InvoiceProcessingResponse(BaseModel):
    thread_id: str
    status: InvoiceProcessingStatus
    result: dict[str, Any]
    review_required: bool
    review: dict[str, Any] | None = None
    review_decision: Literal["approved", "rejected"] | None = None


class HumanReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    feedback: str = Field(default="", max_length=2000)


app = FastAPI(title="DocuFlow AI")


def get_workflow_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}

def serialize_pipeline_result(result: InvoicePipelineResult) -> dict[str, Any]:
    """Serialize a pipeline result without exposing internal file paths."""
    return result.model_dump(
        mode="json",
        exclude={"ingestion": {"document": {"file_path"}}},
    )


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/documents/ingest",
    response_model=DocumentIngestionResponse,
)
async def ingest_pdf(
    request: Request,
    filename: str = Query(min_length=1),
) -> DocumentIngestionResponse:
    display_filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    if not display_filename or Path(display_filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=422,
            detail="filename must be a PDF filename.",
        )

    upload_path: Path | None = None
    try:
        with NamedTemporaryFile(suffix=".pdf", delete=False) as upload:
            upload_path = Path(upload.name)
            received_bytes = 0
            async for chunk in request.stream():
                received_bytes += len(chunk)
                if received_bytes > DEFAULT_MAX_FILE_SIZE_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="PDF exceeds the maximum allowed file size.",
                    )
                upload.write(chunk)

        result = await asyncio.to_thread(load_document, upload_path)

        return DocumentIngestionResponse(
            is_success=result.is_success,
            filename=display_filename,
            document_status=(
                result.document.status if result.document is not None else None
            ),
            text=result.text,
            page_count=result.page_count,
            used_ocr=result.used_ocr,
            ocr_pages=result.ocr_pages,
            metadata=result.metadata,
            error_code=result.error_code,
            error_message=result.error_message,
        )
    finally:
        if upload_path is not None:
            upload_path.unlink(missing_ok=True)


@app.post(
    "/documents/process",
    response_model=InvoiceProcessingResponse,
)
async def process_invoice_document(
    request: Request,
    filename: str = Query(min_length=1),
) -> InvoiceProcessingResponse:
    display_filename = filename.replace("\\", "/").rsplit("/", 1)[-1]

    if not display_filename or Path(display_filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=422,
            detail="filename must be a PDF filename.",
        )

    upload_path: Path | None = None
    thread_id = str(uuid4())

    try:
        with NamedTemporaryFile(suffix=".pdf", delete=False) as upload:
            upload_path = Path(upload.name)
            received_bytes = 0

            async for chunk in request.stream():
                received_bytes += len(chunk)

                if received_bytes > DEFAULT_MAX_FILE_SIZE_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="PDF exceeds the maximum allowed file size.",
                    )

                upload.write(chunk)

        config = get_workflow_config(thread_id)

        final_state = await asyncio.to_thread(
            invoice_workflow.invoke,
            {"file_path": str(upload_path)},
            config,
        )

        result = final_state.get("result")

        if result is None:
            raise HTTPException(
                status_code=500,
                detail="Workflow completed without a processing result.",
            )

        interrupts = final_state.get("__interrupt__", [])
        review_payload = interrupts[0].value if interrupts else None

        return InvoiceProcessingResponse(
            thread_id=thread_id,
            status=result.status,
            result=serialize_pipeline_result(result),
            review_required=bool(interrupts),
            review=review_payload,
            review_decision=final_state.get("review_decision"),
        )
            #         thread_id=thread_id,
            # status=result.status,
            # filename=display_filename,
            # text=result.text,
            # page_count=result.page_count,
            # used_ocr=result.used_ocr,
            # ocr_pages=result.ocr_pages,
            # metadata=result.metadata,
            # error_code=result.error_code,
            # error_message=result.error_message,

    finally:
        if upload_path is not None:
            upload_path.unlink(missing_ok=True)
            
            

@app.post(
    "/documents/reviews/{thread_id}",
    response_model=InvoiceProcessingResponse,
)
async def submit_invoice_review(
    thread_id: str,
    review_request: HumanReviewRequest,
) -> InvoiceProcessingResponse:
    config = get_workflow_config(thread_id)

    snapshot = await asyncio.to_thread(
        invoice_workflow.get_state,
        config,
    )

    if not snapshot.values:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found.",
        )

    is_waiting_for_review = any(
        task.interrupts for task in snapshot.tasks
    )

    if not is_waiting_for_review:
        raise HTTPException(
            status_code=409,
            detail="Workflow is not waiting for human review.",
        )

    final_state = await asyncio.to_thread(
        invoice_workflow.invoke,
        Command(
            resume={
                "decision": review_request.decision,
                "feedback": review_request.feedback,
            }
        ),
        config,
    )

    result = final_state.get("result")

    if result is None:
        raise HTTPException(
            status_code=500,
            detail="Workflow completed without a processing result.",
        )

    interrupts = final_state.get("__interrupt__", [])

    return InvoiceProcessingResponse(
        thread_id=thread_id,
        status=result.status,
        result=serialize_pipeline_result(result),
        review_required=bool(interrupts),
        review=None,
        review_decision=final_state.get("review_decision"),
    )



if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)

import asyncio
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request, UploadFile
from langgraph.types import Command
from pydantic import BaseModel, Field

from docuflow.config.settings import settings
from docuflow.database.checkpointer import create_checkpointer
from docuflow.database.connection import create_connection_pool
from docuflow.graph.workflow import build_invoice_workflow
from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.loader import load_document
from docuflow.ingestion.ocr import OCRPageResult
from docuflow.models.document import DocumentStatus
from docuflow.pipeline.results import InvoicePipelineResult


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
    status: str
    result: dict[str, Any] | None = None
    review_pending: bool = False


class HumanReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    feedback: str = ""


def get_workflow_config(thread_id: str) -> dict[str, Any]:
    """Build the LangGraph configuration for a conversation thread."""
    return {"configurable": {"thread_id": thread_id}}


def serialize_pipeline_result(
    result: InvoicePipelineResult,
) -> dict[str, Any]:
    """Serialize a pipeline result without exposing internal file paths."""
    return result.model_dump(
        mode="json",
        exclude={"ingestion": {"document": {"file_path"}}},
    )


def create_app(checkpointer_factory=None) -> FastAPI:
    """Create the FastAPI application and initialize its workflow."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = None

        try:
            if checkpointer_factory is None:
                pool = create_connection_pool()
                pool.open()

                await asyncio.to_thread(pool.wait, timeout=10)

                checkpointer = create_checkpointer(pool)
                await asyncio.to_thread(checkpointer.setup)
            else:
                checkpointer = checkpointer_factory()

            app.state.invoice_workflow = build_invoice_workflow(
                checkpointer=checkpointer,
            )
            app.state.database_pool = pool

            yield

        finally:
            if pool is not None:
                await asyncio.to_thread(pool.close)

    application = FastAPI(
        title="DocuFlow AI",
        lifespan=lifespan,
    )

    @application.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.post(
        "/documents/ingest",
        response_model=DocumentIngestionResponse,
    )
    async def ingest_pdf(
        file: UploadFile,
    ) -> DocumentIngestionResponse:
        filename = file.filename or ""
        display_filename = filename.replace("\\", "/").rsplit("/", 1)[-1]

        if not display_filename or Path(display_filename).suffix.lower() != ".pdf":
            raise HTTPException(
                status_code=422,
                detail="filename must be a PDF filename.",
            )

        max_upload_size = settings.max_upload_size_mb * 1024 * 1024
        temporary_path: str | None = None
        file_size = 0

        try:
            with tempfile.NamedTemporaryFile(
                suffix=".pdf",
                delete=False,
            ) as temporary_file:
                temporary_path = temporary_file.name

                while chunk := await file.read(1024 * 1024):
                    file_size += len(chunk)

                    if file_size > max_upload_size:
                        raise HTTPException(
                            status_code=413,
                            detail="Uploaded file is too large.",
                        )

                    temporary_file.write(chunk)

            ingestion_result = await asyncio.to_thread(
                load_document,
                temporary_path,
            )

            document_status = None
            if ingestion_result.document is not None:
                document_status = ingestion_result.document.status

            return DocumentIngestionResponse(
                is_success=ingestion_result.is_success,
                filename=display_filename,
                document_status=document_status,
                text=ingestion_result.text,
                page_count=ingestion_result.page_count,
                used_ocr=ingestion_result.used_ocr,
                ocr_pages=ingestion_result.ocr_pages,
                metadata=ingestion_result.metadata,
                error_code=ingestion_result.error_code,
                error_message=ingestion_result.error_message,
            )

        finally:
            await file.close()

            if temporary_path is not None:
                Path(temporary_path).unlink(missing_ok=True)

    @application.post("/documents/process")
    async def process_invoice(
        request: Request,
        file: UploadFile,
        thread_id: str,
    ) -> InvoiceProcessingResponse:
        filename = file.filename or ""
        display_filename = filename.replace("\\", "/").rsplit("/", 1)[-1]

        if not display_filename or Path(display_filename).suffix.lower() != ".pdf":
            raise HTTPException(
                status_code=422,
                detail="filename must be a PDF filename.",
            )

        max_upload_size = settings.max_upload_size_mb * 1024 * 1024
        temporary_path: str | None = None
        file_size = 0

        try:
            with tempfile.NamedTemporaryFile(
                suffix=".pdf",
                delete=False,
            ) as temporary_file:
                temporary_path = temporary_file.name

                while chunk := await file.read(1024 * 1024):
                    file_size += len(chunk)

                    if file_size > max_upload_size:
                        raise HTTPException(
                            status_code=413,
                            detail="Uploaded file is too large.",
                        )

                    temporary_file.write(chunk)

            workflow = request.app.state.invoice_workflow
            config = get_workflow_config(thread_id)

            await asyncio.to_thread(
                workflow.invoke,
                {"file_path": temporary_path},
                config,
            )

            snapshot = await asyncio.to_thread(
                workflow.get_state,
                config,
            )

            state = snapshot.values
            result = state.get("result")

            if result is None:
                raise HTTPException(
                    status_code=500,
                    detail="Invoice processing did not return a result.",
                )

            return InvoiceProcessingResponse(
                thread_id=thread_id,
                status=result.status.value,
                result=serialize_pipeline_result(result),
                review_pending=bool(state.get("review_pending", False)),
            )

        finally:
            await file.close()

            if temporary_path is not None:
                Path(temporary_path).unlink(missing_ok=True)

    @application.post(
        "/documents/reviews/{thread_id}",
    )
    async def submit_invoice_review(
        thread_id: str,
        review_request: HumanReviewRequest,
        request: Request,
    ) -> InvoiceProcessingResponse:
        workflow = request.app.state.invoice_workflow
        config = get_workflow_config(thread_id)

        try:
            snapshot = await asyncio.to_thread(
                workflow.get_state,
                config,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=404,
                detail="Workflow thread not found.",
            ) from exc

        if not snapshot.values:
            raise HTTPException(
                status_code=404,
                detail="Workflow thread not found.",
            )

        if not snapshot.next or "human_review" not in snapshot.next:
            raise HTTPException(
                status_code=409,
                detail="Workflow is not waiting for human review.",
            )

        try:
            await asyncio.to_thread(
                workflow.invoke,
                Command(
                    resume={
                        "decision": review_request.decision,
                        "feedback": review_request.feedback,
                    }
                ),
                config,
            )

            updated_snapshot = await asyncio.to_thread(
                workflow.get_state,
                config,
            )

        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            ) from exc

        state = updated_snapshot.values
        result = state.get("result")

        if result is None:
            raise HTTPException(
                status_code=500,
                detail="Workflow did not return a processing result.",
            )

        return InvoiceProcessingResponse(
            thread_id=thread_id,
            status=result.status.value,
            result=serialize_pipeline_result(result),
            review_pending=bool(state.get("review_pending", False)),
        )

    return application


app = create_app()

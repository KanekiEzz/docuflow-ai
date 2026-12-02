from pathlib import Path

from docuflow.agents.errors import InvoiceExtractionError
from docuflow.agents.extraction_agent import extract_invoice_with_context
from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.loader import IngestionResult, load_document
from docuflow.models.document import DocumentStatus
from docuflow.pipeline.results import (
    InvoicePipelineResult,
    InvoiceProcessingStatus,
    PipelineStage,
)
from docuflow.validation.invoice_validator import (
    ValidationStatus,
    validate_invoice,
)


def _error_code_value(error_code: object | None) -> str | None:
    if error_code is None:
        return None

    return getattr(error_code, "value", str(error_code))


def _failed_result(
    *,
    stage: PipelineStage,
    error_code: str,
    error_message: str,
    ingestion: IngestionResult | None = None,
) -> InvoicePipelineResult:
    return InvoicePipelineResult(
        status=InvoiceProcessingStatus.FAILED,
        ingestion=ingestion,
        failed_stage=stage,
        error_code=error_code,
        error_message=error_message,
    )


def process_invoice(file_path: str | Path) -> InvoicePipelineResult:
    """Run the core invoice processing pipeline."""

    # Stage 1: Ingestion
    try:
        ingestion = load_document(file_path)
    except Exception as exc:  # noqa: BLE001 - isolate unexpected errors at stage boundary
        return _failed_result(
            stage=PipelineStage.INGESTION,
            error_code=IngestionErrorCode.DOCUMENT_PROCESSING_FAILED.value,
            error_message=f"Unexpected ingestion error: {exc}",
        )

    if not ingestion.is_success:
        return _failed_result(
            stage=PipelineStage.INGESTION,
            error_code=_error_code_value(ingestion.error_code)
            or IngestionErrorCode.DOCUMENT_PROCESSING_FAILED.value,
            error_message=ingestion.error_message or "Document ingestion failed.",
            ingestion=ingestion,
        )

    # Successful ingestion does not necessarily mean usable text.
    if not ingestion.text.strip():
        return InvoicePipelineResult(
            status=InvoiceProcessingStatus.NEEDS_REVIEW,
            ingestion=ingestion,
        )

    # Stage 2: Extraction
    try:
        extraction = extract_invoice_with_context(ingestion.text)
    except InvoiceExtractionError as exc:
        return _failed_result(
            stage=PipelineStage.EXTRACTION,
            error_code=_error_code_value(exc.code) or "EXTRACTION_FAILED",
            error_message=exc.message,
            ingestion=ingestion,
        )
    except Exception as exc:  # noqa: BLE001 - isolate unexpected errors at stage boundary
        return _failed_result(
            stage=PipelineStage.EXTRACTION,
            error_code="EXTRACTION_INTERNAL_ERROR",
            error_message=f"Unexpected extraction error: {exc}",
            ingestion=ingestion,
        )

    # Stage 3: Deterministic validation
    try:
        validation = validate_invoice(
            extraction.invoice,
            has_explicit_net_column=extraction.has_explicit_net_column,
            has_explicit_gross_column=extraction.has_explicit_gross_column,
        )
    except Exception as exc:  # noqa: BLE001 - isolate unexpected errors at stage boundary
        return _failed_result(
            stage=PipelineStage.VALIDATION,
            error_code="VALIDATION_INTERNAL_ERROR",
            error_message=f"Unexpected validation error: {exc}",
            ingestion=ingestion,
        )

    # An uncertain ingestion result must remain visible in the final outcome.
    if (
        ingestion.document is not None
        and ingestion.document.status == DocumentStatus.NEEDS_REVIEW
    ):
        final_status = InvoiceProcessingStatus.NEEDS_REVIEW
    elif validation.status == ValidationStatus.INVALID:
        final_status = InvoiceProcessingStatus.INVALID
    elif validation.status == ValidationStatus.NEEDS_REVIEW:
        final_status = InvoiceProcessingStatus.NEEDS_REVIEW
    else:
        final_status = InvoiceProcessingStatus.VALID

    return InvoicePipelineResult(
        status=final_status,
        ingestion=ingestion,
        extraction=extraction,
        validation=validation,
    )

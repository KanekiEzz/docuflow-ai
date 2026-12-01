
from docuflow.agents.extraction_agent import InvoiceExtractionResult
from docuflow.ingestion.loader import IngestionResult
from docuflow.models.invoice import Invoice
from docuflow.pipeline.results import (
    InvoicePipelineResult,
    InvoiceProcessingStatus,
    PipelineStage,
)
from docuflow.validation.invoice_validator import (
    InvoiceValidationResult,
    ValidationStatus,
)


def test_pipeline_result_serializes_nested_models_and_dataclasses():
    invoice = Invoice(invoice_number="INV-001")

    result = InvoicePipelineResult(
        status=InvoiceProcessingStatus.VALID,
        ingestion=IngestionResult(
            is_success=True,
            filename="invoice.pdf",
            text="Invoice INV-001",
        ),
        extraction=InvoiceExtractionResult(
            invoice=invoice,
            has_explicit_net_column=True,
            has_explicit_gross_column=True,
        ),
        validation=InvoiceValidationResult(
            status=ValidationStatus.VALID,
            findings=[],
        ),
    )

    payload = result.model_dump(mode="json")

    assert payload["status"] == "valid"
    assert payload["ingestion"]["is_success"] is True
    assert payload["extraction"]["invoice"]["invoice_number"] == "INV-001"
    assert payload["extraction"]["has_explicit_net_column"] is True
    assert payload["validation"]["status"] == "valid"
    assert payload["validation"]["findings"] == []


def test_pipeline_result_supports_failure_metadata():
    result = InvoicePipelineResult(
        status=InvoiceProcessingStatus.FAILED,
        failed_stage=PipelineStage.EXTRACTION,
        error_code="OLLAMA_CONNECTION_FAILED",
        error_message="Could not connect to Ollama.",
    )

    payload = result.model_dump(mode="json")

    assert payload["status"] == "failed"
    assert payload["failed_stage"] == "extraction"
    assert payload["error_code"] == "OLLAMA_CONNECTION_FAILED"
    assert payload["ingestion"] is None
    assert payload["extraction"] is None
    assert payload["validation"] is None

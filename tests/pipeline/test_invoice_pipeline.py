from pathlib import Path

import pytest

from docuflow.agents.errors import (
    ExtractionErrorCode,
    InvoiceExtractionError,
)
from docuflow.agents.extraction_agent import InvoiceExtractionResult
from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.loader import IngestionResult
from docuflow.models.document import Document, DocumentStatus
from docuflow.models.invoice import Invoice
from docuflow.pipeline import invoice_pipeline
from docuflow.pipeline.results import (
    InvoiceProcessingStatus,
    PipelineStage,
)
from docuflow.validation.invoice_validator import (
    InvoiceValidationResult,
    ValidationStatus,
)


def make_ingestion(
    *,
    text: str = "Invoice INV-001",
    status: DocumentStatus = DocumentStatus.PARSED,
    is_success: bool = True,
) -> IngestionResult:
    return IngestionResult(
        is_success=is_success,
        filename="invoice.pdf",
        document=Document(
            filename="invoice.pdf",
            file_path=Path("invoice.pdf"),
            status=status,
        ),
        text=text,
        error_code=(
            None if is_success else IngestionErrorCode.DOCUMENT_PROCESSING_FAILED
        ),
        error_message=None if is_success else "Ingestion failed.",
    )


def make_extraction() -> InvoiceExtractionResult:
    return InvoiceExtractionResult(
        invoice=Invoice(invoice_number="INV-001"),
        has_explicit_net_column=True,
        has_explicit_gross_column=True,
    )


def make_validation(
    status: ValidationStatus = ValidationStatus.VALID,
) -> InvoiceValidationResult:
    return InvoiceValidationResult(status=status, findings=[])


def test_process_invoice_returns_valid_result(monkeypatch):
    ingestion = make_ingestion()
    extraction = make_extraction()
    validation = make_validation()

    monkeypatch.setattr(
        invoice_pipeline,
        "load_document",
        lambda _: ingestion,
    )
    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        lambda _: extraction,
    )
    monkeypatch.setattr(
        invoice_pipeline,
        "validate_invoice",
        lambda *args, **kwargs: validation,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.VALID
    assert result.ingestion is ingestion
    assert result.extraction is extraction
    assert result.validation is validation
    assert result.failed_stage is None


def test_process_invoice_returns_invalid_when_validation_fails(monkeypatch):
    ingestion = make_ingestion()
    extraction = make_extraction()
    validation = make_validation(ValidationStatus.INVALID)

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)
    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        lambda _: extraction,
    )
    monkeypatch.setattr(
        invoice_pipeline,
        "validate_invoice",
        lambda *args, **kwargs: validation,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.INVALID
    assert result.validation.status == ValidationStatus.INVALID


def test_process_invoice_preserves_ocr_uncertainty(monkeypatch):
    ingestion = make_ingestion(status=DocumentStatus.NEEDS_REVIEW)
    extraction = make_extraction()
    validation = make_validation()

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)
    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        lambda _: extraction,
    )
    monkeypatch.setattr(
        invoice_pipeline,
        "validate_invoice",
        lambda *args, **kwargs: validation,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.NEEDS_REVIEW
    assert result.validation.status == ValidationStatus.VALID


def test_process_invoice_stops_when_text_is_empty(monkeypatch):
    ingestion = make_ingestion(text="")

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)

    def unexpected_extraction(_):
        pytest.fail("Extraction must not run when ingestion text is empty.")

    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        unexpected_extraction,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.NEEDS_REVIEW
    assert result.ingestion is ingestion
    assert result.extraction is None
    assert result.validation is None


def test_process_invoice_returns_failed_on_ingestion_failure(monkeypatch):
    ingestion = make_ingestion(is_success=False)

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)

    def unexpected_extraction(_):
        pytest.fail("Extraction must not run after ingestion failure.")

    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        unexpected_extraction,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.FAILED
    assert result.failed_stage == PipelineStage.INGESTION
    assert result.ingestion is ingestion
    assert result.extraction is None


def test_process_invoice_returns_failed_on_extraction_error(monkeypatch):
    ingestion = make_ingestion()

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)

    def fail_extraction(_):
        raise InvoiceExtractionError(
            code=ExtractionErrorCode.OLLAMA_CONNECTION_FAILED,
            message="Ollama is unavailable.",
        )

    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        fail_extraction,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.FAILED
    assert result.failed_stage == PipelineStage.EXTRACTION
    assert result.error_code == "OLLAMA_CONNECTION_FAILED"
    assert result.error_message == "Ollama is unavailable."
    assert result.ingestion is ingestion


def test_process_invoice_returns_failed_on_validation_error(monkeypatch):
    ingestion = make_ingestion()
    extraction = make_extraction()

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)
    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        lambda _: extraction,
    )

    def fail_validation(*args, **kwargs):
        raise RuntimeError("Unexpected validation failure.")

    monkeypatch.setattr(
        invoice_pipeline,
        "validate_invoice",
        fail_validation,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.FAILED
    assert result.failed_stage == PipelineStage.VALIDATION
    assert result.error_code == "VALIDATION_INTERNAL_ERROR"
    assert result.ingestion is ingestion


# set 7 Hardening


def test_process_invoice_passes_extraction_context_to_validation(monkeypatch):
    ingestion = make_ingestion()
    extraction = make_extraction()
    validation = make_validation()
    captured = {}

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)
    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        lambda _: extraction,
    )

    def capture_validation(invoice, **kwargs):
        captured["invoice"] = invoice
        captured.update(kwargs)
        return validation

    monkeypatch.setattr(
        invoice_pipeline,
        "validate_invoice",
        capture_validation,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.VALID
    assert captured["invoice"] is extraction.invoice
    assert captured["has_explicit_net_column"] is True
    assert captured["has_explicit_gross_column"] is True


def test_process_invoice_returns_needs_review_when_validation_needs_review(
    monkeypatch,
):
    ingestion = make_ingestion()
    extraction = make_extraction()
    validation = make_validation(ValidationStatus.NEEDS_REVIEW)

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)
    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        lambda _: extraction,
    )
    monkeypatch.setattr(
        invoice_pipeline,
        "validate_invoice",
        lambda *args, **kwargs: validation,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.NEEDS_REVIEW
    assert result.validation is validation


def test_process_invoice_returns_failed_on_unexpected_extraction_error(
    monkeypatch,
):
    ingestion = make_ingestion()

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)

    def fail_extraction(_):
        raise RuntimeError("Unexpected extraction failure.")

    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        fail_extraction,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.FAILED
    assert result.failed_stage == PipelineStage.EXTRACTION
    assert result.error_code == "EXTRACTION_INTERNAL_ERROR"


def test_ocr_uncertainty_takes_precedence_over_validation_invalid(
    monkeypatch,
):
    ingestion = make_ingestion(status=DocumentStatus.NEEDS_REVIEW)
    extraction = make_extraction()
    validation = make_validation(ValidationStatus.INVALID)

    monkeypatch.setattr(invoice_pipeline, "load_document", lambda _: ingestion)
    monkeypatch.setattr(
        invoice_pipeline,
        "extract_invoice_with_context",
        lambda _: extraction,
    )
    monkeypatch.setattr(
        invoice_pipeline,
        "validate_invoice",
        lambda *args, **kwargs: validation,
    )

    result = invoice_pipeline.process_invoice("invoice.pdf")

    assert result.status == InvoiceProcessingStatus.NEEDS_REVIEW
    assert result.validation.status == ValidationStatus.INVALID


from enum import StrEnum

from pydantic import BaseModel

from docuflow.agents.extraction_agent import InvoiceExtractionResult
from docuflow.ingestion.loader import IngestionResult
from docuflow.validation.invoice_validator import InvoiceValidationResult


class InvoiceProcessingStatus(StrEnum):
    VALID = "valid"
    INVALID = "invalid"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class PipelineStage(StrEnum):
    INGESTION = "ingestion"
    EXTRACTION = "extraction"
    VALIDATION = "validation"


class InvoicePipelineResult(BaseModel):
    status: InvoiceProcessingStatus

    ingestion: IngestionResult | None = None
    extraction: InvoiceExtractionResult | None = None
    validation: InvoiceValidationResult | None = None

    failed_stage: PipelineStage | None = None
    error_code: str | None = None
    error_message: str | None = None

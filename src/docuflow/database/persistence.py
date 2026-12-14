from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session, sessionmaker

from docuflow.database.models import (
    DocumentRecord,
    InvoiceLineItemRecord,
    InvoicePartyRecord,
    InvoiceRecord,
    ValidationEvidenceRecord,
    ValidationFindingRecord,
    ValidationRunRecord,
)
from docuflow.database.repositories.invoice_repository import InvoiceRepository
from docuflow.models.document import DocumentStatus, DocumentType
from docuflow.models.party import Party
from docuflow.pipeline.results import (
    InvoicePipelineResult,
    InvoiceProcessingStatus,
)
from docuflow.validation.invoice_validator import (
    DEFAULT_TOLERANCE,
    ValidationEvidence,
    ValidationFinding,
)


@dataclass(frozen=True)
class PersistedInvoice:
    """Identifiers returned after successfully persisting a pipeline result."""

    document_id: UUID
    invoice_id: UUID | None
    validation_id: UUID | None
    status: InvoiceProcessingStatus


def _document_status(result: InvoicePipelineResult) -> str:
    document = result.ingestion.document if result.ingestion else None

    if document is not None:
        return document.status.value

    if result.status == InvoiceProcessingStatus.FAILED:
        return DocumentStatus.FAILED.value

    return DocumentStatus.NEEDS_REVIEW.value


def _document_type(result: InvoicePipelineResult) -> str:
    document = result.ingestion.document if result.ingestion else None

    if document is not None:
        return document.document_type.value

    return DocumentType.UNKNOWN.value


def _document_filename(result: InvoicePipelineResult) -> str:
    if result.ingestion is None:
        raise ValueError("Cannot persist a result without ingestion information.")

    filename = (
        result.ingestion.document.filename
        if result.ingestion.document is not None
        else result.ingestion.filename
    )

    if not filename:
        raise ValueError("The ingestion result does not contain a filename.")

    return filename


def _document_id(result: InvoicePipelineResult) -> UUID:
    document = result.ingestion.document if result.ingestion else None

    if document is None:
        return uuid4()

    return UUID(document.document_id)


def _map_party(*, role: str, party: Party) -> InvoicePartyRecord:
    return InvoicePartyRecord(
        role=role,
        name=party.name,
        address=party.address,
        tax_id=party.tax_id,
        email=party.email,
        phone=party.phone,
    )


def _map_finding_evidence(
    evidence_items: list[ValidationEvidence] | None,
    *,
    fallback_filename: str,
) -> list[ValidationEvidenceRecord]:
    records = []

    for evidence in evidence_items or []:
        original_value = evidence.original_value

        records.append(
            ValidationEvidenceRecord(
                source_document=evidence.source_document or fallback_filename,
                page_number=evidence.page_number,
                extracted_field=evidence.extracted_field,
                original_value=(
                    str(original_value) if original_value is not None else None
                ),
                snippet=evidence.snippet,
            )
        )

    return records


def _map_finding(
    finding: ValidationFinding,
    *,
    fallback_filename: str,
) -> ValidationFindingRecord:
    return ValidationFindingRecord(
        code=finding.code,
        field=finding.field,
        message=finding.message,
        line_number=finding.line_number,
        expected=finding.expected,
        actual=finding.actual,
        difference=finding.difference,
        evidence=_map_finding_evidence(
            finding.evidence,
            fallback_filename=fallback_filename,
        ),
    )


def _build_invoice_record(
    result: InvoicePipelineResult,
    *,
    document: DocumentRecord,
    tolerance: Decimal,
) -> tuple[InvoiceRecord | None, UUID | None]:
    if result.extraction is None:
        if result.validation is not None:
            raise ValueError(
                "A validation result cannot be persisted without extraction data."
            )

        return None, None

    invoice = result.extraction.invoice

    invoice_record = InvoiceRecord(
        invoice_id=uuid4(),
        document=document,
        invoice_number=invoice.invoice_number,
        issue_date=invoice.issue_date,
        due_date=invoice.due_date,
        subtotal=invoice.subtotal,
        tax_amount=invoice.tax_amount,
        total=invoice.total,
        currency=invoice.currency,
    )

    if invoice.vendor is not None:
        invoice_record.parties.append(_map_party(role="vendor", party=invoice.vendor))

    if invoice.customer is not None:
        invoice_record.parties.append(
            _map_party(role="customer", party=invoice.customer)
        )

    for line_number, item in enumerate(invoice.line_items, start=1):
        invoice_record.line_items.append(
            InvoiceLineItemRecord(
                line_number=line_number,
                description=item.description,
                sku=item.sku,
                quantity=item.quantity,
                unit_price=item.unit_price,
                tax_rate=item.tax_rate,
                net_amount=item.net_amount,
                gross_amount=item.gross_amount,
            )
        )

    validation_id = None

    if result.validation is not None:
        validation_id = uuid4()

        validation_run = ValidationRunRecord(
            validation_id=validation_id,
            status=result.validation.status.value,
            tolerance=tolerance,
        )

        for finding in result.validation.findings:
            validation_run.findings.append(
                _map_finding(
                    finding,
                    fallback_filename=document.filename,
                )
            )

        invoice_record.validation_runs.append(validation_run)

    return invoice_record, validation_id


def persist_pipeline_result(
    session_factory: sessionmaker[Session],
    result: InvoicePipelineResult,
    *,
    storage_key: str,
    tolerance: Decimal = DEFAULT_TOLERANCE,
) -> PersistedInvoice:
    """
    Persist a pipeline result atomically.

    The caller must provide a durable storage key for the original document.
    All related database records are committed in one transaction.
    """
    if not storage_key or not storage_key.strip():
        raise ValueError("storage_key must be a non-empty durable storage reference.")

    if tolerance < 0:
        raise ValueError("Tolerance cannot be negative.")

    filename = _document_filename(result)
    source_document = result.ingestion.document

    document_record = DocumentRecord(
        document_id=_document_id(result),
        filename=filename,
        storage_key=storage_key,
        file_size_bytes=(
            source_document.file_size_bytes if source_document is not None else None
        ),
        document_type=_document_type(result),
        status=_document_status(result),
    )

    invoice_record, validation_id = _build_invoice_record(
        result,
        document=document_record,
        tolerance=tolerance,
    )

    if invoice_record is not None:
        document_record.invoice = invoice_record

    with session_factory() as session, session.begin():
        repository = InvoiceRepository(session)
        repository.add_document(document_record)
        session.flush()

        persisted_document_id = document_record.document_id
        persisted_invoice_id = (
            invoice_record.invoice_id if invoice_record is not None else None
        )

    return PersistedInvoice(
        document_id=persisted_document_id,
        invoice_id=persisted_invoice_id,
        validation_id=validation_id,
        status=result.status,
    )

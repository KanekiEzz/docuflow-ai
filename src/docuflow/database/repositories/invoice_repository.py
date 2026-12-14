from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from docuflow.database.models import (
    DocumentRecord,
    InvoiceRecord,
    ValidationFindingRecord,
    ValidationRunRecord,
)


class InvoiceRepository:
    """Repository for invoice persistence and retrieval."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add_document(self, document: DocumentRecord) -> None:
        """Add a document and its related invoice records to the session."""
        self.session.add(document)

    def get_by_id(self, invoice_id: UUID) -> InvoiceRecord | None:
        """Retrieve an invoice with its related persistence records."""
        statement = (
            select(InvoiceRecord)
            .where(InvoiceRecord.invoice_id == invoice_id)
            .options(
                selectinload(InvoiceRecord.document),
                selectinload(InvoiceRecord.parties),
                selectinload(InvoiceRecord.line_items),
                selectinload(InvoiceRecord.validation_runs)
                .selectinload(ValidationRunRecord.findings)
                .selectinload(ValidationFindingRecord.evidence),
            )
        )

        return self.session.scalar(statement)

    def get_by_document_id(self, document_id: UUID) -> InvoiceRecord | None:
        """Retrieve an invoice using its source document ID."""
        statement = select(InvoiceRecord).where(
            InvoiceRecord.document_id == document_id
        )

        return self.session.scalar(statement)

    def get_document(self, document_id: UUID) -> DocumentRecord | None:
        """Retrieve a document by its ID."""
        return self.session.get(DocumentRecord, document_id)

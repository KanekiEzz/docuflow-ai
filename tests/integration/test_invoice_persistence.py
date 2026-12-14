import os
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session, sessionmaker

from docuflow.agents.extraction_agent import InvoiceExtractionResult
from docuflow.database.engine import create_sqlalchemy_engine
from docuflow.database.models import DocumentRecord
from docuflow.database.persistence import persist_pipeline_result
from docuflow.database.repositories.invoice_repository import InvoiceRepository
from docuflow.database.session import create_session_factory
from docuflow.ingestion.loader import IngestionResult
from docuflow.models.document import Document, DocumentStatus, DocumentType
from docuflow.models.invoice import Invoice
from docuflow.models.line_item import LineItem
from docuflow.models.party import Party
from docuflow.pipeline.results import (
    InvoicePipelineResult,
    InvoiceProcessingStatus,
)
from docuflow.validation.invoice_validator import (
    InvoiceValidationResult,
    ValidationEvidence,
    ValidationFinding,
    ValidationStatus,
)

pytestmark = pytest.mark.skipif(
    os.getenv("DOCUFLOW_RUN_POSTGRES_INTEGRATION") != "1",
    reason="PostgreSQL integration tests are opt-in.",
)


@pytest.fixture
def postgres_session_factory():
    """Provide a real PostgreSQL session factory and clean up test records."""
    engine = create_sqlalchemy_engine()
    session_factory = create_session_factory(engine)
    created_document_ids: list[UUID] = []

    try:
        yield session_factory, created_document_ids
    finally:
        # Delete only documents created by this test fixture.
        # ORM cascades remove their invoice-related records.
        with session_factory() as session, session.begin():
            repository = InvoiceRepository(session)

            for document_id in created_document_ids:
                document = repository.get_document(document_id)

                if document is None:
                    continue

                invoice = repository.get_by_document_id(document_id)

                if invoice is not None:
                    session.delete(invoice)
                    session.flush()

                session.delete(document)

        engine.dispose()


def make_pipeline_result(
    document_id: UUID,
) -> InvoicePipelineResult:
    """Build a representative pipeline result without calling OCR or Ollama."""

    document = Document(
        document_id=str(document_id),
        filename="integration-invoice.pdf",
        file_path=Path("/tmp/integration-invoice.pdf"),
        document_type=DocumentType.INVOICE,
        status=DocumentStatus.PARSED,
        file_size_bytes=1024,
    )

    ingestion = IngestionResult(
        is_success=True,
        filename=document.filename,
        document=document,
        text="Integration test invoice content",
        page_count=1,
        used_ocr=False,
    )

    invoice = Invoice(
        invoice_number="TEST-2026-001",
        vendor=Party(
            name="Integration Vendor",
            address="1 Test Street",
            tax_id="VENDOR-123",
            email="vendor@example.com",
            phone="+212600000001",
        ),
        customer=Party(
            name="Integration Customer",
            address="2 Test Street",
            tax_id="CUSTOMER-456",
            email="customer@example.com",
            phone="+212600000002",
        ),
        line_items=[
            LineItem(
                description="Integration test item",
                sku="TEST-SKU-001",
                quantity=Decimal("2"),
                unit_price=Decimal("50.00"),
                tax_rate=Decimal("20"),
                net_amount=Decimal("100.00"),
                gross_amount=Decimal("120.00"),
            ),
        ],
        subtotal=Decimal("100.00"),
        tax_amount=Decimal("20.00"),
        total=Decimal("120.00"),
        currency="MAD",
    )

    extraction = InvoiceExtractionResult(
        invoice=invoice,
        has_explicit_net_column=True,
        has_explicit_gross_column=True,
    )

    evidence = ValidationEvidence(
        source_document=None,
        page_number=1,
        extracted_field="total",
        original_value=Decimal("119.50"),
        snippet="Total: 119.50 MAD",
    )

    finding = ValidationFinding(
        code="AMOUNT_MISMATCH",
        field="total",
        message="Extracted total does not match the calculated value.",
        expected=Decimal("120.00"),
        actual=Decimal("119.50"),
        difference=Decimal("0.50"),
        evidence=[evidence],
    )

    validation = InvoiceValidationResult(
        status=ValidationStatus.INVALID,
        findings=[finding],
    )

    return InvoicePipelineResult(
        status=InvoiceProcessingStatus.INVALID,
        ingestion=ingestion,
        extraction=extraction,
        validation=validation,
    )


def test_persist_pipeline_result_saves_invoice_and_related_records(
    postgres_session_factory,
):
    session_factory, created_document_ids = postgres_session_factory

    document_id = uuid4()
    created_document_ids.append(document_id)

    result = make_pipeline_result(document_id)

    persisted = persist_pipeline_result(
        session_factory,
        result,
        storage_key=f"integration-tests/{document_id}/invoice.pdf",
    )

    assert persisted.document_id == document_id
    assert persisted.invoice_id is not None
    assert persisted.validation_id is not None
    assert persisted.status == InvoiceProcessingStatus.INVALID

    # Retrieve the invoice and all its related records.
    with session_factory() as session:
        repository = InvoiceRepository(session)

        invoice = repository.get_by_id(persisted.invoice_id)

        assert invoice is not None
        assert invoice.invoice_number == "TEST-2026-001"
        assert invoice.currency == "MAD"
        assert invoice.total == Decimal("120.00")

        # Source document relation.
        assert invoice.document.document_id == document_id
        assert invoice.document.filename == "integration-invoice.pdf"
        assert invoice.document.storage_key == (
            f"integration-tests/{document_id}/invoice.pdf"
        )

        # Vendor and customer.
        assert len(invoice.parties) == 2

        parties_by_role = {
            party.role: party for party in invoice.parties
        }

        assert parties_by_role["vendor"].name == "Integration Vendor"
        assert parties_by_role["customer"].name == "Integration Customer"

        # Invoice line items.
        assert len(invoice.line_items) == 1

        line_item = invoice.line_items[0]

        assert line_item.line_number == 1
        assert line_item.description == "Integration test item"
        assert line_item.quantity == Decimal("2.0000")
        assert line_item.unit_price == Decimal("50.0000")
        assert line_item.gross_amount == Decimal("120.00")

        # Validation run.
        assert len(invoice.validation_runs) == 1

        validation_run = invoice.validation_runs[0]

        assert validation_run.validation_id == persisted.validation_id
        assert validation_run.status == ValidationStatus.INVALID.value
        assert validation_run.tolerance == Decimal("0.01")

        # Validation finding.
        assert len(validation_run.findings) == 1

        finding = validation_run.findings[0]

        assert finding.code == "AMOUNT_MISMATCH"
        assert finding.field == "total"
        assert finding.expected == Decimal("120.00")
        assert finding.actual == Decimal("119.50")
        assert finding.difference == Decimal("0.50")

        # Validation evidence.
        assert len(finding.evidence) == 1

        evidence = finding.evidence[0]

        assert evidence.source_document == "integration-invoice.pdf"
        assert evidence.page_number == 1
        assert evidence.extracted_field == "total"
        assert evidence.original_value == "119.50"
        assert evidence.snippet == "Total: 119.50 MAD"

        # Repository lookup by document ID.
        invoice_by_document = repository.get_by_document_id(document_id)

        assert invoice_by_document is not None
        assert invoice_by_document.invoice_id == persisted.invoice_id

        # Document lookup.
        document_record = repository.get_document(document_id)

        assert document_record is not None
        assert document_record.status == DocumentStatus.PARSED.value


def test_persist_pipeline_result_rolls_back_on_failure(
    postgres_session_factory,
    monkeypatch,
):
    session_factory, created_document_ids = postgres_session_factory

    document_id = uuid4()
    created_document_ids.append(document_id)

    result = make_pipeline_result(document_id)

    original_add_document = InvoiceRepository.add_document

    def add_document_then_fail(
        repository: InvoiceRepository,
        document: DocumentRecord,
    ) -> None:
        original_add_document(repository, document)

        # Force SQLAlchemy to send the INSERT before raising.
        repository.session.flush()

        raise RuntimeError("Simulated persistence failure.")

    monkeypatch.setattr(
        InvoiceRepository,
        "add_document",
        add_document_then_fail,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated persistence failure",
    ):
        persist_pipeline_result(
            session_factory,
            result,
            storage_key=f"integration-tests/{document_id}/invoice.pdf",
        )

    # The transaction must have rolled back the document and its invoice.
    with session_factory() as session:
        repository = InvoiceRepository(session)

        assert repository.get_document(document_id) is None
        assert repository.get_by_document_id(document_id) is None

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from docuflow.database.base import Base


class DocumentRecord(Base):
    __tablename__ = "documents"

    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer)
    document_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="invoice",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="received",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    invoice: Mapped["InvoiceRecord | None"] = relationship(
        back_populates="document",
        uselist=False,
    )


class InvoiceRecord(Base):
    __tablename__ = "invoices"

    invoice_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("documents.document_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    invoice_number: Mapped[str | None] = mapped_column(String(100))
    issue_date: Mapped[date | None] = mapped_column(Date)
    due_date: Mapped[date | None] = mapped_column(Date)
    subtotal: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    tax_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    total: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    currency: Mapped[str | None] = mapped_column(String(3))

    document: Mapped[DocumentRecord] = relationship(
        back_populates="invoice",
    )
    parties: Mapped[list["InvoicePartyRecord"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
    )
    line_items: Mapped[list["InvoiceLineItemRecord"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="InvoiceLineItemRecord.line_number",
    )
    validation_runs: Mapped[list["ValidationRunRecord"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="ValidationRunRecord.created_at",
    )


class InvoicePartyRecord(Base):
    __tablename__ = "invoice_parties"
    __table_args__ = (
        UniqueConstraint("invoice_id", "role"),
        CheckConstraint(
            "role IN ('vendor', 'customer')",
            name="valid_party_role",
        ),
    )

    party_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    invoice_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("invoices.invoice_id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    tax_id: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))

    invoice: Mapped[InvoiceRecord] = relationship(back_populates="parties")


class InvoiceLineItemRecord(Base):
    __tablename__ = "invoice_line_items"
    __table_args__ = (
        UniqueConstraint("invoice_id", "line_number"),
        CheckConstraint("line_number > 0", name="positive_line_number"),
    )

    line_item_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    invoice_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("invoices.invoice_id", ondelete="CASCADE"),
        nullable=False,
    )
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    sku: Mapped[str | None] = mapped_column(String(100))
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    tax_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    net_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    gross_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))

    invoice: Mapped[InvoiceRecord] = relationship(
        back_populates="line_items",
    )


class ValidationRunRecord(Base):
    __tablename__ = "validation_runs"

    validation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    invoice_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("invoices.invoice_id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    tolerance: Mapped[Decimal] = mapped_column(
        Numeric(18, 2),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    invoice: Mapped[InvoiceRecord] = relationship(
        back_populates="validation_runs",
    )
    findings: Mapped[list["ValidationFindingRecord"]] = relationship(
        back_populates="validation_run",
        cascade="all, delete-orphan",
    )


class ValidationFindingRecord(Base):
    __tablename__ = "validation_findings"

    finding_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    validation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("validation_runs.validation_id", ondelete="CASCADE"),
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(100), nullable=False)
    field: Mapped[str | None] = mapped_column(String(100))
    message: Mapped[str] = mapped_column(Text, nullable=False)
    line_number: Mapped[int | None] = mapped_column(Integer)
    expected: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    actual: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    difference: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))

    validation_run: Mapped[ValidationRunRecord] = relationship(
        back_populates="findings",
    )
    evidence: Mapped[list["ValidationEvidenceRecord"]] = relationship(
        back_populates="finding",
        cascade="all, delete-orphan",
    )


class ValidationEvidenceRecord(Base):
    __tablename__ = "validation_evidence"

    evidence_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    finding_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("validation_findings.finding_id", ondelete="CASCADE"),
        nullable=False,
    )
    source_document: Mapped[str] = mapped_column(String(255), nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer)
    extracted_field: Mapped[str] = mapped_column(String(100), nullable=False)
    original_value: Mapped[str | None] = mapped_column(Text)
    snippet: Mapped[str | None] = mapped_column(Text)

    finding: Mapped[ValidationFindingRecord] = relationship(
        back_populates="evidence",
    )

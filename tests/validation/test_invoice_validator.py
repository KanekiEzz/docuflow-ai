from dataclasses import asdict
from decimal import Decimal

import pytest

from docuflow.models.invoice import Invoice
from docuflow.models.line_item import LineItem
from docuflow.validation.invoice_validator import (
    ValidationEvidence,
    ValidationStatus,
    validate_invoice,
)


def make_valid_invoice() -> Invoice:
    return Invoice(
        line_items=[
            LineItem(
                description="Keyboard",
                quantity=Decimal(2),
                unit_price=Decimal(100),
                tax_rate=Decimal(18),
                net_amount=Decimal("200.00"),
                gross_amount=Decimal("236.00"),
            )
        ],
        subtotal=Decimal("200.00"),
        tax_amount=Decimal("36.00"),
        total=Decimal("236.00"),
    )


def test_valid_invoice():
    result = validate_invoice(make_valid_invoice())

    assert result.status == ValidationStatus.VALID
    assert result.findings == []


def test_invoice_with_amount_mismatch():
    invoice = make_valid_invoice()
    invoice.line_items[0].gross_amount = Decimal("250.00")

    result = validate_invoice(invoice)

    assert result.status == ValidationStatus.INVALID
    assert any(
        finding.code == "AMOUNT_MISMATCH"
        and finding.field == "gross_amount"
        and finding.line_number == 1
        for finding in result.findings
    )


def test_missing_extracted_value_needs_review():
    invoice = make_valid_invoice()
    invoice.tax_amount = None

    result = validate_invoice(invoice)

    assert result.status == ValidationStatus.NEEDS_REVIEW
    assert any(
        finding.code == "MISSING_EXTRACTED_VALUE" and finding.field == "tax_amount"
        for finding in result.findings
    )


def test_missing_calculation_input_needs_review():
    invoice = make_valid_invoice()
    invoice.line_items[0].tax_rate = None

    result = validate_invoice(invoice)

    assert result.status == ValidationStatus.NEEDS_REVIEW
    assert any(
        finding.code == "CALCULATION_INCOMPLETE" and finding.field == "gross_amount"
        for finding in result.findings
    )


def test_difference_within_tolerance_is_valid():
    invoice = make_valid_invoice()
    invoice.total = Decimal("236.01")

    result = validate_invoice(invoice)

    assert result.status == ValidationStatus.VALID
    assert result.findings == []


def test_difference_above_default_tolerance_is_invalid():
    invoice = make_valid_invoice()
    invoice.total = Decimal("236.011")

    result = validate_invoice(invoice)

    assert result.status == ValidationStatus.INVALID
    assert any(
        finding.code == "AMOUNT_MISMATCH" and finding.field == "total"
        for finding in result.findings
    )


def test_empty_invoice_needs_review():
    result = validate_invoice(Invoice())

    assert result.status == ValidationStatus.NEEDS_REVIEW
    assert any(finding.code == "NO_LINE_ITEMS" for finding in result.findings)


def test_negative_tolerance_is_rejected():
    with pytest.raises(ValueError, match="Tolerance cannot be negative"):
        validate_invoice(
            make_valid_invoice(),
            tolerance=Decimal("-0.01"),
        )


def test_validation_does_not_modify_extracted_values():
    invoice = make_valid_invoice()
    original_total = invoice.total
    original_gross = invoice.line_items[0].gross_amount

    validate_invoice(invoice)

    assert invoice.total == original_total
    assert invoice.line_items[0].gross_amount == original_gross


def test_validation_finding_includes_supplied_source_evidence():
    invoice = make_valid_invoice()
    invoice.total = Decimal("237.00")
    evidence = ValidationEvidence(
        source_document="invoice-001.pdf",
        page_number=2,
        extracted_field="total",
        original_value=Decimal("237.00"),
        snippet="Total: 237.00",
    )

    result = validate_invoice(
        invoice,
        evidence_by_field={"total": [evidence]},
    )

    finding = next(finding for finding in result.findings if finding.field == "total")
    assert finding.evidence == [evidence]
    assert asdict(finding)["evidence"] == [
        {
            "source_document": "invoice-001.pdf",
            "page_number": 2,
            "extracted_field": "total",
            "original_value": Decimal("237.00"),
            "snippet": "Total: 237.00",
        }
    ]


def test_validation_finding_distinguishes_unavailable_and_empty_evidence():
    invoice_without_evidence = make_valid_invoice()
    invoice_without_evidence.total = Decimal("237.00")

    unavailable_result = validate_invoice(invoice_without_evidence)
    unavailable_finding = next(
        finding for finding in unavailable_result.findings if finding.field == "total"
    )
    assert unavailable_finding.evidence is None

    empty_result = validate_invoice(
        invoice_without_evidence,
        evidence_by_field={"total": []},
    )
    empty_finding = next(
        finding for finding in empty_result.findings if finding.field == "total"
    )
    assert empty_finding.evidence == []


def test_missing_gross_amount_needs_review():
    invoice = make_valid_invoice()
    invoice.line_items[0].gross_amount = None
    # print("---+--\n",invoice.line_items[0].gross_amount)

    result = validate_invoice(invoice)

    assert result.status == ValidationStatus.NEEDS_REVIEW
    assert any(
        finding.code == "MISSING_EXTRACTED_VALUE"
        and finding.field == "gross_amount"
        and finding.line_number == 1
        for finding in result.findings
    )


def test_missing_gross_amount_is_ignored_when_source_has_no_gross_column():
    invoice = make_valid_invoice()
    invoice.line_items[0].gross_amount = None

    result = validate_invoice(
        invoice,
        has_explicit_gross_column=False,
    )

    assert result.status == ValidationStatus.VALID
    assert not any(finding.field == "gross_amount" for finding in result.findings)


def test_missing_net_amount_is_ignored_when_source_has_no_net_column():
    invoice = make_valid_invoice()
    invoice.line_items[0].net_amount = None

    result = validate_invoice(
        invoice,
        has_explicit_net_column=False,
    )

    assert not any(finding.field == "net_amount" for finding in result.findings)


def test_net_amount_is_validated_when_source_has_net_column():
    invoice = make_valid_invoice()
    invoice.line_items[0].net_amount = None

    result = validate_invoice(
        invoice,
        has_explicit_net_column=True,
    )

    assert any(
        finding.code == "MISSING_EXTRACTED_VALUE"
        and finding.field == "net_amount"
        for finding in result.findings
    )


def test_missing_net_amount_needs_review_by_default():
    invoice = make_valid_invoice()
    invoice.line_items[0].net_amount = None

    result = validate_invoice(invoice)

    assert result.status == ValidationStatus.NEEDS_REVIEW
    assert any(
        finding.code == "MISSING_EXTRACTED_VALUE"
        and finding.field == "net_amount"
        for finding in result.findings
    )

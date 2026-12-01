from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from docuflow.models.invoice import Invoice
from docuflow.validation.calculations import calculate_invoice

DEFAULT_TOLERANCE = Decimal("0.01")


class ValidationStatus(StrEnum):
    VALID = "valid"
    INVALID = "invalid"
    NEEDS_REVIEW = "needs_review"


@dataclass(frozen=True)
class ValidationEvidence:
    source_document: str | None
    page_number: int | None
    extracted_field: str
    original_value: str | Decimal | None
    snippet: str | None


@dataclass
class ValidationFinding:
    code: str
    field: str
    message: str
    line_number: int | None = None
    expected: Decimal | None = None
    actual: Decimal | None = None
    difference: Decimal | None = None
    evidence: list[ValidationEvidence] | None = None


@dataclass
class InvoiceValidationResult:
    status: ValidationStatus
    findings: list[ValidationFinding] = field(default_factory=list)


def _compare_amount(
    *,
    field_name: str,
    expected: Decimal | None,
    actual: Decimal | None,
    tolerance: Decimal,
    line_number: int | None = None,
    evidence: list[ValidationEvidence] | None = None,
) -> ValidationFinding | None:
    if expected is None:
        return ValidationFinding(
            code="CALCULATION_INCOMPLETE",
            field=field_name,
            message=f"Cannot calculate expected {field_name}.",
            line_number=line_number,
            evidence=evidence,
        )

    if actual is None:
        return ValidationFinding(
            code="MISSING_EXTRACTED_VALUE",
            field=field_name,
            message=f"Extracted {field_name} is missing.",
            line_number=line_number,
            expected=expected,
            evidence=evidence,
        )

    difference = abs(expected - actual)

    if difference > tolerance:
        return ValidationFinding(
            code="AMOUNT_MISMATCH",
            field=field_name,
            message=f"Extracted {field_name} does not match the calculated value.",
            line_number=line_number,
            expected=expected,
            actual=actual,
            difference=difference,
            evidence=evidence,
        )

    return None


def validate_invoice(
    invoice: Invoice,
    tolerance: Decimal = DEFAULT_TOLERANCE,
    *,
    has_explicit_net_column: bool | None = None,
    has_explicit_gross_column: bool | None = None,
    evidence_by_field: Mapping[str, list[ValidationEvidence]] | None = None,
) -> InvoiceValidationResult:
    if tolerance < 0:
        raise ValueError("Tolerance cannot be negative.")

    findings = []

    if not invoice.line_items:
        findings.append(
            ValidationFinding(
                code="NO_LINE_ITEMS",
                field="line_items",
                message="Invoice has no line items to validate.",
            )
        )

    calculation = calculate_invoice(invoice)

    fields_to_validate = []

    if has_explicit_net_column is not False:
        fields_to_validate.append("net_amount")

    if has_explicit_gross_column is not False:
        fields_to_validate.append("gross_amount")

    for index, (item, calculated) in enumerate(
        zip(invoice.line_items, calculation.line_items),
        start=1,
    ):
        for field_name in fields_to_validate:
            finding = _compare_amount(
                field_name=field_name,
                expected=getattr(calculated, field_name),
                actual=getattr(item, field_name),
                tolerance=tolerance,
                line_number=index,
                evidence=(
                    evidence_by_field.get(f"line_items[{index}].{field_name}")
                    if evidence_by_field is not None
                    else None
                ),
            )

            if finding is not None:
                findings.append(finding)

    invoice_amounts = (
        ("subtotal", calculation.subtotal, invoice.subtotal),
        ("tax_amount", calculation.tax_amount, invoice.tax_amount),
        ("total", calculation.total, invoice.total),
    )

    for field_name, expected, actual in invoice_amounts:
        finding = _compare_amount(
            field_name=field_name,
            expected=expected,
            actual=actual,
            tolerance=tolerance,
            evidence=(
                evidence_by_field.get(field_name)
                if evidence_by_field is not None
                else None
            ),
        )

        if finding is not None:
            findings.append(finding)

    if any(f.code == "AMOUNT_MISMATCH" for f in findings):
        status = ValidationStatus.INVALID
    elif findings:
        status = ValidationStatus.NEEDS_REVIEW
    else:
        status = ValidationStatus.VALID

    return InvoiceValidationResult(
        status=status,
        findings=findings,
    )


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


@dataclass
class ValidationFinding:
    code: str
    field: str
    message: str
    line_number: int | None = None
    expected: Decimal | None = None
    actual: Decimal | None = None
    difference: Decimal | None = None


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
) -> ValidationFinding | None:
    if expected is None:
        return ValidationFinding(
            code="CALCULATION_INCOMPLETE",
            field=field_name,
            message=f"Cannot calculate expected {field_name}.",
            line_number=line_number,
        )

    if actual is None:
        return ValidationFinding(
            code="MISSING_EXTRACTED_VALUE",
            field=field_name,
            message=f"Extracted {field_name} is missing.",
            line_number=line_number,
            expected=expected,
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
        )

    return None


def validate_invoice(
    invoice: Invoice,
    tolerance: Decimal = DEFAULT_TOLERANCE,
    *,
    has_explicit_gross_column: bool | None = None,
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

    fields_to_validate = ["net_amount"]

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

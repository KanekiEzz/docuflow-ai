from pydantic import BaseModel

from docuflow.models.invoice import Invoice
from docuflow.validation.invoice_validator import ValidationStatus


class EvaluationCase(BaseModel):
    case_id: str
    invoice_text: str
    expected_invoice: Invoice
    expected_validation_status: ValidationStatus
    expected_review_required: bool


def build_evaluation_dataset() -> list[EvaluationCase]:
    """Return small, deterministic synthetic invoice cases with ground truth."""
    valid_invoice = Invoice(
        invoice_number="INV-EVAL-001",
        vendor={"name": "Example Supplier", "tax_id": "TAX-001"},
        currency="USD",
        line_items=[
            {
                "description": "Widget",
                "sku": "W-001",
                "quantity": "1",
                "unit_price": "10.00",
                "tax_rate": "0",
                "net_amount": "10.00",
                "gross_amount": "10.00",
            }
        ],
        subtotal="10.00",
        tax_amount="0.00",
        total="10.00",
    )
    invalid_invoice = valid_invoice.model_copy(deep=True)
    invalid_invoice.invoice_number = "INV-EVAL-002"
    invalid_invoice.total = invalid_invoice.total + 1
    incomplete_invoice = Invoice(invoice_number="INV-EVAL-003")

    return [
        EvaluationCase(
            case_id="valid-invoice",
            invoice_text=(
                "INVOICE INV-EVAL-001; Example Supplier; Widget W-001; "
                "quantity 1; unit price 10.00 USD; total 10.00."
            ),
            expected_invoice=valid_invoice,
            expected_validation_status=ValidationStatus.VALID,
            expected_review_required=False,
        ),
        EvaluationCase(
            case_id="invalid-invoice-total",
            invoice_text=(
                "INVOICE INV-EVAL-002; total 11.00 USD; "
                "line values imply a total of 10.00 USD."
            ),
            expected_invoice=invalid_invoice,
            expected_validation_status=ValidationStatus.INVALID,
            expected_review_required=True,
        ),
        EvaluationCase(
            case_id="incomplete-invoice",
            invoice_text="INVOICE INV-EVAL-003; missing line items and totals.",
            expected_invoice=incomplete_invoice,
            expected_validation_status=ValidationStatus.NEEDS_REVIEW,
            expected_review_required=True,
        ),
    ]

from pydantic import BaseModel

from docuflow.models.invoice import Invoice
from docuflow.models.purchase_order import PurchaseOrder
from docuflow.validation.invoice_validator import ValidationStatus
from docuflow.validation.purchase_order_matcher import MatchStatus


class EvaluationCase(BaseModel):
    case_id: str
    invoice_text: str
    purchase_order_text: str
    expected_invoice: Invoice
    expected_purchase_order: PurchaseOrder
    expected_validation_status: ValidationStatus
    expected_match_status: MatchStatus
    expected_review_required: bool


def build_evaluation_dataset() -> list[EvaluationCase]:
    """Return small, deterministic synthetic cases with explicit ground truth."""
    valid_invoice = Invoice(
        invoice_number="INV-EVAL-001",
        purchase_order_number="PO-EVAL-001",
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
    matching_po = PurchaseOrder(
        po_number="PO-EVAL-001",
        supplier={"name": "Example Supplier", "tax_id": "TAX-001"},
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
    invalid_invoice.purchase_order_number = "PO-EVAL-002"
    invalid_invoice.total = invalid_invoice.total + 1
    invalid_po = matching_po.model_copy(deep=True)
    invalid_po.po_number = "PO-EVAL-002"

    missing_reference_invoice = valid_invoice.model_copy(deep=True)
    missing_reference_invoice.invoice_number = "INV-EVAL-003"
    missing_reference_invoice.purchase_order_number = None
    missing_reference_po = matching_po.model_copy(deep=True)
    missing_reference_po.po_number = "PO-EVAL-003"

    unmatched_invoice = valid_invoice.model_copy(deep=True)
    unmatched_invoice.invoice_number = "INV-EVAL-004"
    unmatched_invoice.purchase_order_number = "PO-EVAL-004"
    unmatched_po = matching_po.model_copy(deep=True)
    unmatched_po.po_number = "PO-EVAL-004"
    unmatched_po.line_items[0].sku = "OTHER-004"
    unmatched_po.line_items[0].description = "Other product"

    ambiguous_invoice = valid_invoice.model_copy(deep=True)
    ambiguous_invoice.invoice_number = "INV-EVAL-005"
    ambiguous_invoice.purchase_order_number = "PO-EVAL-005"
    ambiguous_invoice.line_items[0].sku = None
    ambiguous_po = matching_po.model_copy(deep=True)
    ambiguous_po.po_number = "PO-EVAL-005"
    ambiguous_po.line_items = [
        ambiguous_po.line_items[0].model_copy(deep=True),
        ambiguous_po.line_items[0].model_copy(deep=True),
    ]
    ambiguous_po.line_items[0].sku = "W-005-A"
    ambiguous_po.line_items[1].sku = "W-005-B"

    return [
        EvaluationCase(
            case_id="valid-match",
            invoice_text=(
                "INVOICE INV-EVAL-001; PO PO-EVAL-001; Example Supplier; "
                "Widget W-001; quantity 1; unit price 10.00 USD; total 10.00."
            ),
            purchase_order_text=(
                "PURCHASE ORDER PO-EVAL-001; Example Supplier; Widget W-001; "
                "quantity 1; unit price 10.00 USD; total 10.00."
            ),
            expected_invoice=valid_invoice,
            expected_purchase_order=matching_po,
            expected_validation_status=ValidationStatus.VALID,
            expected_match_status=MatchStatus.MATCHED,
            expected_review_required=False,
        ),
        EvaluationCase(
            case_id="invalid-invoice",
            invoice_text=(
                "INVOICE INV-EVAL-002; PO PO-EVAL-002; total 11.00 USD; "
                "line values imply a total of 10.00 USD."
            ),
            purchase_order_text=(
                "PURCHASE ORDER PO-EVAL-002; Example Supplier; Widget W-001; "
                "quantity 1; unit price 10.00 USD."
            ),
            expected_invoice=invalid_invoice,
            expected_purchase_order=invalid_po,
            expected_validation_status=ValidationStatus.INVALID,
            expected_match_status=MatchStatus.MATCHED,
            expected_review_required=True,
        ),
        EvaluationCase(
            case_id="missing-po-reference",
            invoice_text=(
                "INVOICE INV-EVAL-003; Example Supplier; Widget W-001; "
                "quantity 1; unit price 10.00 USD; total 10.00."
            ),
            purchase_order_text=(
                "PURCHASE ORDER PO-EVAL-003; Example Supplier; Widget W-001; "
                "quantity 1; unit price 10.00 USD; total 10.00."
            ),
            expected_invoice=missing_reference_invoice,
            expected_purchase_order=missing_reference_po,
            expected_validation_status=ValidationStatus.VALID,
            expected_match_status=MatchStatus.NEEDS_REVIEW,
            expected_review_required=True,
        ),
        EvaluationCase(
            case_id="unmatched-invoice-line",
            invoice_text=(
                "INVOICE INV-EVAL-004; PO PO-EVAL-004; Widget W-001; "
                "quantity 1; unit price 10.00 USD."
            ),
            purchase_order_text=(
                "PURCHASE ORDER PO-EVAL-004; Other product OTHER-004; "
                "quantity 1; unit price 10.00 USD."
            ),
            expected_invoice=unmatched_invoice,
            expected_purchase_order=unmatched_po,
            expected_validation_status=ValidationStatus.VALID,
            expected_match_status=MatchStatus.MISMATCH,
            expected_review_required=True,
        ),
        EvaluationCase(
            case_id="ambiguous-po-lines",
            invoice_text=(
                "INVOICE INV-EVAL-005; PO PO-EVAL-005; Widget; "
                "quantity 1; unit price 10.00 USD."
            ),
            purchase_order_text=(
                "PURCHASE ORDER PO-EVAL-005; two Widget lines with distinct SKUs."
            ),
            expected_invoice=ambiguous_invoice,
            expected_purchase_order=ambiguous_po,
            expected_validation_status=ValidationStatus.VALID,
            expected_match_status=MatchStatus.NEEDS_REVIEW,
            expected_review_required=True,
        ),
    ]

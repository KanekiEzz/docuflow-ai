from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from docuflow.models.invoice import Invoice
from docuflow.models.line_item import LineItem
from docuflow.models.purchase_order import PurchaseOrder

DEFAULT_TOLERANCE = Decimal("0.01")


class MatchStatus(StrEnum):
    MATCHED = "matched"
    MISMATCH = "mismatch"
    NEEDS_REVIEW = "needs_review"


@dataclass
class MatchFinding:
    code: str
    field: str
    message: str
    invoice_value: str | Decimal | None = None
    po_value: str | Decimal | None = None
    difference: Decimal | None = None


@dataclass
class PurchaseOrderMatchResult:
    status: MatchStatus
    findings: list[MatchFinding] = field(default_factory=list)


# ---------------------------------------------------------------------
# Normalization helpers
# ---------------------------------------------------------------------


def normalize_reference(value: str) -> str:
    """Normalize a document reference for comparison."""
    return value.strip().upper()


def normalize_party_name(value: str) -> str:
    """Normalize a party name for comparison."""
    return " ".join(value.casefold().split())


def normalize_sku(value: str) -> str:
    """Normalize an SKU for comparison."""
    return value.strip().upper()


def normalize_description(value: str) -> str:
    """Normalize a product description for comparison."""
    return " ".join(value.casefold().split())


def normalize_currency(value: str) -> str:
    """Normalize a currency code for comparison."""
    return value.strip().upper()


# ---------------------------------------------------------------------
# Document-level matching
# ---------------------------------------------------------------------


def match_po_reference(
    invoice_reference: str | None,
    po_reference: str | None,
) -> MatchFinding | None:
    """Compare the invoice PO reference with the purchase order number."""

    original_invoice_reference = invoice_reference
    original_po_reference = po_reference

    normalized_invoice_reference = (
        normalize_reference(invoice_reference) if invoice_reference else ""
    )
    normalized_po_reference = normalize_reference(po_reference) if po_reference else ""

    if not normalized_invoice_reference or not normalized_po_reference:
        return MatchFinding(
            code="MISSING_PO_REFERENCE",
            field="purchase_order_number",
            message="Invoice or purchase order reference is missing.",
            invoice_value=original_invoice_reference,
            po_value=original_po_reference,
        )

    if normalized_invoice_reference != normalized_po_reference:
        return MatchFinding(
            code="PO_REFERENCE_MISMATCH",
            field="purchase_order_number",
            message="Invoice PO reference does not match the purchase order number.",
            invoice_value=original_invoice_reference,
            po_value=original_po_reference,
        )

    return None


def match_supplier(
    invoice: Invoice,
    purchase_order: PurchaseOrder,
) -> MatchFinding | None:
    """Compare the invoice vendor with the PO supplier."""

    vendor = invoice.vendor
    supplier = purchase_order.supplier

    vendor_name = normalize_party_name(vendor.name) if vendor and vendor.name else ""

    supplier_name = (
        normalize_party_name(supplier.name) if supplier and supplier.name else ""
    )

    if not vendor_name:
        return MatchFinding(
            code="MISSING_INVOICE_VENDOR",
            field="vendor",
            message="Invoice vendor name is missing.",
            invoice_value=vendor.name if vendor else None,
            po_value=supplier.name if supplier else None,
        )

    if not supplier_name:
        return MatchFinding(
            code="MISSING_PO_SUPPLIER",
            field="supplier",
            message="Purchase order supplier name is missing.",
            invoice_value=vendor.name if vendor else None,
            po_value=supplier.name if supplier else None,
        )

    if vendor_name != supplier_name:
        return MatchFinding(
            code="SUPPLIER_MISMATCH",
            field="supplier",
            message="Invoice vendor does not match the PO supplier.",
            invoice_value=vendor.name,
            po_value=supplier.name,
        )

    return None


def match_supplier_tax_id(
    invoice: Invoice,
    purchase_order: PurchaseOrder,
) -> MatchFinding | None:
    """Compare supplier tax IDs between invoice and purchase order."""

    vendor = invoice.vendor
    supplier = purchase_order.supplier

    invoice_tax_id = (
        normalize_reference(vendor.tax_id) if vendor and vendor.tax_id else ""
    )

    po_tax_id = (
        normalize_reference(supplier.tax_id) if supplier and supplier.tax_id else ""
    )

    if not invoice_tax_id:
        return MatchFinding(
            code="MISSING_INVOICE_TAX_ID",
            field="vendor.tax_id",
            message="Invoice vendor tax ID is missing.",
            invoice_value=vendor.tax_id if vendor else None,
            po_value=supplier.tax_id if supplier else None,
        )

    if not po_tax_id:
        return MatchFinding(
            code="MISSING_PO_TAX_ID",
            field="supplier.tax_id",
            message="Purchase order supplier tax ID is missing.",
            invoice_value=vendor.tax_id if vendor else None,
            po_value=supplier.tax_id if supplier else None,
        )

    if invoice_tax_id != po_tax_id:
        return MatchFinding(
            code="SUPPLIER_TAX_ID_MISMATCH",
            field="supplier.tax_id",
            message="Invoice vendor tax ID does not match the PO supplier tax ID.",
            invoice_value=vendor.tax_id,
            po_value=supplier.tax_id,
        )

    return None


def match_currency(
    invoice: Invoice,
    purchase_order: PurchaseOrder,
) -> MatchFinding | None:
    """Compare invoice and purchase order currencies."""

    invoice_currency = normalize_currency(invoice.currency) if invoice.currency else ""

    po_currency = (
        normalize_currency(purchase_order.currency) if purchase_order.currency else ""
    )

    if not invoice_currency:
        return MatchFinding(
            code="MISSING_INVOICE_CURRENCY",
            field="currency",
            message="Invoice currency is missing.",
            invoice_value=invoice.currency,
            po_value=purchase_order.currency,
        )

    if not po_currency:
        return MatchFinding(
            code="MISSING_PO_CURRENCY",
            field="currency",
            message="Purchase order currency is missing.",
            invoice_value=invoice.currency,
            po_value=purchase_order.currency,
        )

    if invoice_currency != po_currency:
        return MatchFinding(
            code="CURRENCY_MISMATCH",
            field="currency",
            message="Invoice currency does not match the purchase order currency.",
            invoice_value=invoice.currency,
            po_value=purchase_order.currency,
        )

    return None


# ---------------------------------------------------------------------
# PO line identification
# ---------------------------------------------------------------------


def find_matching_po_line(
    invoice_item: LineItem,
    po_items: list[LineItem],
    excluded_indices: set[int] | None = None,
) -> tuple[int | None, bool]:
    """
    Find the matching PO line.

    Returns:
        (index, False): one matching line found.
        (None, True): multiple matching lines found.
        (None, False): no matching line found.
    """

    if excluded_indices is None:
        excluded_indices = set()

    invoice_sku = normalize_sku(invoice_item.sku) if invoice_item.sku else ""

    # First, search for an exact SKU match.
    if invoice_sku:
        sku_matches = [
            index
            for index, po_item in enumerate(po_items)
            if index not in excluded_indices
            and po_item.sku
            and normalize_sku(po_item.sku)
            and invoice_sku == normalize_sku(po_item.sku)
        ]

        if len(sku_matches) == 1:
            return sku_matches[0], False

        if len(sku_matches) > 1:
            return None, True

    # Fall back to description matching.
    invoice_description = normalize_description(invoice_item.description)

    if not invoice_description:
        return None, False

    description_matches = [
        index
        for index, po_item in enumerate(po_items)
        if index not in excluded_indices
        and normalize_description(po_item.description)
        and invoice_description == normalize_description(po_item.description)
    ]

    if len(description_matches) == 1:
        return description_matches[0], False

    if len(description_matches) > 1:
        return None, True

    return None, False


# ---------------------------------------------------------------------
# Line-level matching
# ---------------------------------------------------------------------


def match_line_description(
    invoice_item: LineItem,
    po_item: LineItem,
) -> MatchFinding | None:
    """Compare invoice and purchase order line descriptions."""

    invoice_description = normalize_description(invoice_item.description)
    po_description = normalize_description(po_item.description)

    if not invoice_description or not po_description:
        return MatchFinding(
            code="MISSING_DESCRIPTION",
            field="description",
            message="Invoice or purchase order line description is missing.",
            invoice_value=invoice_item.description,
            po_value=po_item.description,
        )

    if invoice_description != po_description:
        return MatchFinding(
            code="DESCRIPTION_MISMATCH",
            field="description",
            message="Invoice line description does not match the PO line description.",
            invoice_value=invoice_item.description,
            po_value=po_item.description,
        )

    return None


def match_line_quantity(
    invoice_item: LineItem,
    po_item: LineItem,
) -> MatchFinding | None:
    """Compare invoice and purchase order line quantities."""

    if invoice_item.quantity is None or po_item.quantity is None:
        return MatchFinding(
            code="MISSING_QUANTITY",
            field="quantity",
            message="Invoice or purchase order line quantity is missing.",
            invoice_value=invoice_item.quantity,
            po_value=po_item.quantity,
        )

    if invoice_item.quantity != po_item.quantity:
        return MatchFinding(
            code="QUANTITY_MISMATCH",
            field="quantity",
            message="Invoice line quantity does not match the PO line quantity.",
            invoice_value=invoice_item.quantity,
            po_value=po_item.quantity,
        )

    return None


def match_line_unit_price(
    invoice_item: LineItem,
    po_item: LineItem,
    tolerance: Decimal = DEFAULT_TOLERANCE,
) -> MatchFinding | None:
    """Compare invoice and purchase order line unit prices."""

    if tolerance < 0:
        raise ValueError("Tolerance cannot be negative.")

    invoice_price = invoice_item.unit_price
    po_price = po_item.unit_price

    if invoice_price is None or po_price is None:
        return MatchFinding(
            code="MISSING_UNIT_PRICE",
            field="unit_price",
            message="Invoice or purchase order line unit price is missing.",
            invoice_value=invoice_price,
            po_value=po_price,
        )

    difference = abs(invoice_price - po_price)

    if difference > tolerance:
        return MatchFinding(
            code="UNIT_PRICE_MISMATCH",
            field="unit_price",
            message="Invoice line unit price does not match the PO line unit price.",
            invoice_value=invoice_price,
            po_value=po_price,
            difference=difference,
        )

    return None


def match_line_item(
    invoice_item: LineItem,
    po_item: LineItem,
    tolerance: Decimal = DEFAULT_TOLERANCE,
) -> list[MatchFinding]:
    """Compare an invoice line with its corresponding PO line."""

    findings: list[MatchFinding] = []

    invoice_sku = normalize_sku(invoice_item.sku) if invoice_item.sku else ""

    po_sku = normalize_sku(po_item.sku) if po_item.sku else ""

    if invoice_sku and not po_sku:
        findings.append(
            MatchFinding(
                code="MISSING_PO_SKU",
                field="sku",
                message="Purchase order line is missing its SKU.",
                invoice_value=invoice_item.sku,
                po_value=po_item.sku,
            )
        )

    if invoice_sku and po_sku:
        if invoice_sku != po_sku:
            findings.append(
                MatchFinding(
                    code="SKU_MISMATCH",
                    field="sku",
                    message="Invoice line SKU does not match the PO line SKU.",
                    invoice_value=invoice_item.sku,
                    po_value=po_item.sku,
                )
            )
    else:
        description_finding = match_line_description(
            invoice_item,
            po_item,
        )

        if description_finding is not None:
            findings.append(description_finding)

    quantity_finding = match_line_quantity(invoice_item, po_item)

    if quantity_finding is not None:
        findings.append(quantity_finding)

    price_finding = match_line_unit_price(
        invoice_item,
        po_item,
        tolerance,
    )

    if price_finding is not None:
        findings.append(price_finding)

    return findings


# ---------------------------------------------------------------------
# Main purchase order matching
# ---------------------------------------------------------------------


def match_purchase_order(
    invoice: Invoice,
    purchase_order: PurchaseOrder,
    tolerance: Decimal = DEFAULT_TOLERANCE,
) -> PurchaseOrderMatchResult:
    """Compare an invoice against its purchase order."""

    if tolerance < 0:
        raise ValueError("Tolerance cannot be negative.")

    findings: list[MatchFinding] = []

    # Compare document-level fields.
    checks = [
        match_po_reference(
            invoice.purchase_order_number,
            purchase_order.po_number,
        ),
        match_supplier(invoice, purchase_order),
        match_supplier_tax_id(invoice, purchase_order),
        match_currency(invoice, purchase_order),
    ]

    findings.extend(finding for finding in checks if finding is not None)

    # Handle missing line items.
    if not invoice.line_items or not purchase_order.line_items:
        findings.append(
            MatchFinding(
                code="MISSING_LINE_ITEMS",
                field="line_items",
                message="Invoice or purchase order has no line items.",
            )
        )

    else:
        matched_po_lines: set[int] = set()

        for invoice_item in invoice.line_items:
            po_index, is_ambiguous = find_matching_po_line(
                invoice_item,
                purchase_order.line_items,
                matched_po_lines,
            )

            if is_ambiguous:
                findings.append(
                    MatchFinding(
                        code="AMBIGUOUS_PO_LINE",
                        field="line_items",
                        message=(
                            "Multiple purchase order lines could match "
                            "this invoice line. Manual review is required."
                        ),
                        invoice_value=invoice_item.description,
                    )
                )
                continue

            if po_index is None:
                findings.append(
                    MatchFinding(
                        code="UNMATCHED_INVOICE_LINE",
                        field="line_items",
                        message="Invoice line has no corresponding purchase order line.",
                        invoice_value=invoice_item.description,
                    )
                )
                continue

            matched_po_lines.add(po_index)

            po_item = purchase_order.line_items[po_index]

            findings.extend(
                match_line_item(
                    invoice_item,
                    po_item,
                    tolerance,
                )
            )

        # Extra PO lines require manual review.
        for index, po_item in enumerate(purchase_order.line_items):
            if index not in matched_po_lines:
                findings.append(
                    MatchFinding(
                        code="EXTRA_PO_LINE",
                        field="line_items",
                        message="Purchase order contains a line not found on the invoice.",
                        po_value=po_item.description,
                    )
                )

    # Determine final status.
    mismatch_codes = {
        "PO_REFERENCE_MISMATCH",
        "SUPPLIER_MISMATCH",
        "SUPPLIER_TAX_ID_MISMATCH",
        "CURRENCY_MISMATCH",
        "SKU_MISMATCH",
        "DESCRIPTION_MISMATCH",
        "QUANTITY_MISMATCH",
        "UNIT_PRICE_MISMATCH",
        "UNMATCHED_INVOICE_LINE",
    }

    if any(finding.code in mismatch_codes for finding in findings):
        status = MatchStatus.MISMATCH

    elif findings:
        status = MatchStatus.NEEDS_REVIEW

    else:
        status = MatchStatus.MATCHED

    return PurchaseOrderMatchResult(
        status=status,
        findings=findings,
    )

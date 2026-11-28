from decimal import Decimal

import pytest

from docuflow.models.invoice import Invoice
from docuflow.models.line_item import LineItem
from docuflow.models.party import Party
from docuflow.models.purchase_order import PurchaseOrder
from docuflow.validation.purchase_order_matcher import (
    MatchStatus,
    find_matching_po_line,
    match_currency,
    match_line_description,
    match_line_item,
    match_line_unit_price,
    match_po_reference,
    match_purchase_order,
    match_supplier,
    match_supplier_tax_id,
)


def test_matching_invoice_and_purchase_order():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.MATCHED
    assert result.findings == []


def test_matching_detects_sku_mismatch():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-002",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.MISMATCH
    assert any(finding.code == "SKU_MISMATCH" for finding in result.findings)
    assert not any(
        finding.code == "UNMATCHED_INVOICE_LINE" for finding in result.findings
    )


def test_matching_detects_quantity_mismatch():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(30),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.MISMATCH
    assert any(finding.code == "QUANTITY_MISMATCH" for finding in result.findings)


def test_matching_detects_unit_price_mismatch():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.60"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.MISMATCH
    assert any(finding.code == "UNIT_PRICE_MISMATCH" for finding in result.findings)


def test_matching_requires_review_when_supplier_tax_id_is_missing():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.NEEDS_REVIEW
    assert any(finding.code == "MISSING_INVOICE_TAX_ID" for finding in result.findings)


def test_matching_requires_review_for_extra_po_line():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            ),
            LineItem(
                description="Coffee 250g",
                sku="C-001",
                quantity=Decimal(5),
                unit_price=Decimal("30.00"),
            ),
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.NEEDS_REVIEW
    assert any(finding.code == "EXTRA_PO_LINE" for finding in result.findings)


def test_matching_detects_unmatched_invoice_line():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                sku="M-001",
                quantity=Decimal(10),
                unit_price=Decimal("8.00"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Water 330ml",
                sku="W-001",
                quantity=Decimal(24),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.MISMATCH
    assert any(finding.code == "UNMATCHED_INVOICE_LINE" for finding in result.findings)


def test_matching_detects_po_reference_mismatch():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
    )

    purchase_order = PurchaseOrder(
        po_number="PO-002",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.MISMATCH
    assert any(finding.code == "PO_REFERENCE_MISMATCH" for finding in result.findings)


def test_matching_requires_review_for_ambiguous_po_lines():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                sku="MILK-001",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                sku="MILK-002",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            ),
            LineItem(
                description="Milk 1L",
                sku="MILK-003",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            ),
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.NEEDS_REVIEW
    assert any(finding.code == "AMBIGUOUS_PO_LINE" for finding in result.findings)


def test_matching_requires_review_when_po_sku_is_missing():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                sku="MILK-001",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.NEEDS_REVIEW
    assert any(finding.code == "MISSING_PO_SKU" for finding in result.findings)


def test_matching_uses_description_when_invoice_sku_is_missing():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                sku="MILK-001",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.MATCHED
    assert result.findings == []


def test_matching_requires_review_when_po_reference_is_missing():
    invoice = Invoice(
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                sku="MILK-001",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                sku="MILK-001",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.NEEDS_REVIEW
    assert any(finding.code == "MISSING_PO_REFERENCE" for finding in result.findings)


def test_matching_requires_review_when_invoice_has_no_line_items():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                sku="MILK-001",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.NEEDS_REVIEW
    assert any(finding.code == "MISSING_LINE_ITEMS" for finding in result.findings)


def test_matching_rejects_negative_tolerance():
    invoice_item = LineItem(
        description="Milk 1L",
        quantity=Decimal(10),
        unit_price=Decimal("5.00"),
    )

    po_item = LineItem(
        description="Milk 1L",
        quantity=Decimal(10),
        unit_price=Decimal("5.00"),
    )

    with pytest.raises(ValueError, match="Tolerance cannot be negative"):
        match_line_unit_price(
            invoice_item,
            po_item,
            tolerance=Decimal("-0.01"),
        )


def test_matching_requires_review_when_po_has_no_line_items():
    invoice = Invoice(
        purchase_order_number="PO-001",
        vendor=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[
            LineItem(
                description="Milk 1L",
                sku="MILK-001",
                quantity=Decimal(10),
                unit_price=Decimal("5.00"),
            )
        ],
    )

    purchase_order = PurchaseOrder(
        po_number="PO-001",
        supplier=Party(name="Acme Ltd", tax_id="123456"),
        currency="MAD",
        line_items=[],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.NEEDS_REVIEW
    assert any(finding.code == "MISSING_LINE_ITEMS" for finding in result.findings)


def test_matching_treats_whitespace_po_reference_as_missing():
    finding = match_po_reference("   ", "PO-001")

    assert finding is not None
    assert finding.code == "MISSING_PO_REFERENCE"
    assert finding.invoice_value == "   "
    assert finding.po_value == "PO-001"


def test_matching_treats_whitespace_supplier_name_as_missing():
    invoice = Invoice(
        vendor=Party(name="   "),
    )
    purchase_order = PurchaseOrder(
        supplier=Party(name="Acme Ltd"),
    )

    finding = match_supplier(invoice, purchase_order)

    assert finding is not None
    assert finding.code == "MISSING_INVOICE_VENDOR"
    assert finding.invoice_value == "   "
    assert finding.po_value == "Acme Ltd"


def test_matching_treats_whitespace_tax_id_as_missing():
    invoice = Invoice(
        vendor=Party(name="Acme Ltd", tax_id="   "),
    )
    purchase_order = PurchaseOrder(
        supplier=Party(name="Acme Ltd", tax_id="123456"),
    )

    finding = match_supplier_tax_id(invoice, purchase_order)

    assert finding is not None
    assert finding.code == "MISSING_INVOICE_TAX_ID"
    assert finding.invoice_value == "   "
    assert finding.po_value == "123456"


def test_matching_treats_whitespace_currency_as_missing():
    invoice = Invoice(currency="   ")
    purchase_order = PurchaseOrder(currency="MAD")

    finding = match_currency(invoice, purchase_order)

    assert finding is not None
    assert finding.code == "MISSING_INVOICE_CURRENCY"
    assert finding.invoice_value == "   "
    assert finding.po_value == "MAD"


def test_matching_does_not_match_whitespace_only_skus():
    invoice_item = LineItem(
        description="Milk 1L",
        sku="   ",
    )

    po_items = [
        LineItem(
            description="Water 330ml",
            sku="   ",
        )
    ]

    index, ambiguous = find_matching_po_line(
        invoice_item,
        po_items,
    )

    assert index is None
    assert ambiguous is False


def test_matching_does_not_match_whitespace_only_descriptions():
    invoice_item = LineItem(description="   ")
    po_item = LineItem(description="   ")

    finding = match_line_description(invoice_item, po_item)

    assert finding is not None
    assert finding.code == "MISSING_DESCRIPTION"


def test_matching_requires_review_for_duplicate_po_skus():
    invoice_item = LineItem(
        description="Milk 1L",
        sku="MILK-001",
    )
    po_items = [
        LineItem(description="Milk 1L", sku=" milk-001 "),
        LineItem(description="Milk 1L", sku="MILK-001"),
    ]

    index, ambiguous = find_matching_po_line(invoice_item, po_items)

    assert index is None
    assert ambiguous is True


def test_matching_preserves_whitespace_po_sku_in_review_finding():
    invoice_item = LineItem(
        description="Milk 1L",
        sku="MILK-001",
    )
    po_item = LineItem(
        description="Milk 1L",
        sku="   ",
    )

    result = match_line_item(invoice_item, po_item)

    finding = next(finding for finding in result if finding.code == "MISSING_PO_SKU")
    assert finding.invoice_value == "MILK-001"
    assert finding.po_value == "   "

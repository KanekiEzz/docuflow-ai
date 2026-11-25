from decimal import Decimal

from docuflow.models.invoice import Invoice
from docuflow.models.purchase_order import PurchaseOrder
from docuflow.models.party import Party
from docuflow.models.line_item import LineItem
from docuflow.validation.purchase_order_matcher import (
    MatchStatus,
    match_purchase_order,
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
                quantity=Decimal("24"),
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
                quantity=Decimal("24"),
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
                quantity=Decimal("24"),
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
                quantity=Decimal("24"),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.MISMATCH
    assert any(
        finding.code == "SKU_MISMATCH"
        for finding in result.findings
    )
    assert not any(
        finding.code == "UNMATCHED_INVOICE_LINE"
        for finding in result.findings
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
                quantity=Decimal("30"),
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
                quantity=Decimal("24"),
                unit_price=Decimal("2.50"),
            )
        ],
    )

    result = match_purchase_order(invoice, purchase_order)

    assert result.status == MatchStatus.MISMATCH
    assert any(
        finding.code == "QUANTITY_MISMATCH"
        for finding in result.findings
    )
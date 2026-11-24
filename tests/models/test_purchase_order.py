from datetime import date
from decimal import Decimal

from docuflow.models.line_item import LineItem
from docuflow.models.party import Party
from docuflow.models.purchase_order import PurchaseOrder


def test_purchase_order_with_all_fields():
    po = PurchaseOrder(
        po_number="PO-2026-001",
        po_date=date(2026, 8, 1),
        delivery_date=date(2026, 8, 8),
        supplier=Party(name="Fictional Gulf Foods LLC"),
        buyer=Party(name="Example Grocery Trading LLC"),
        line_items=[
            LineItem(
                sku="SUP-WAT-330",
                description="Sparkling Water 330ml",
                quantity=Decimal("24"),
                unit_price=Decimal("2.50"),
                tax_rate=Decimal("5"),
                net_amount=Decimal("60.00"),
            )
        ],
        subtotal=Decimal("60.00"),
        tax_amount=Decimal("3.00"),
        total=Decimal("63.00"),
        currency="AED",
    )

    assert po.po_number == "PO-2026-001"
    assert po.supplier.name == "Fictional Gulf Foods LLC"
    assert po.buyer.name == "Example Grocery Trading LLC"
    assert po.line_items[0].sku == "SUP-WAT-330"
    assert po.line_items[0].quantity == Decimal("24")
    assert po.total == Decimal("63.00")


def test_purchase_order_with_missing_optional_fields():
    po = PurchaseOrder()

    assert po.po_number is None
    assert po.supplier is None
    assert po.line_items == []
    assert po.total is None


def test_purchase_order_has_independent_line_items():
    first = PurchaseOrder()
    second = PurchaseOrder()

    first.line_items.append(
        LineItem(description="Sparkling Water 330ml")
    )

    assert len(first.line_items) == 1
    assert len(second.line_items) == 0


def test_purchase_order_serialization():
    po = PurchaseOrder(
        po_number="PO-2026-001",
        po_date=date(2026, 8, 1),
        total=Decimal("63.00"),
        currency="AED",
    )

    data = po.model_dump()

    assert data["po_number"] == "PO-2026-001"
    assert data["po_date"] == date(2026, 8, 1)
    assert data["total"] == Decimal("63.00")

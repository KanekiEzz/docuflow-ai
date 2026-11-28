from datetime import date
from decimal import Decimal

from docuflow.models.invoice import Invoice
from docuflow.models.line_item import LineItem
from docuflow.models.party import Party


def test_invoice_with_all_fields():
    invoice = Invoice(
        invoice_number="INV-001",
        issue_date=date(2026, 11, 20),
        due_date=date(2026, 12, 20),
        vendor=Party(name="TechVision"),
        customer=Party(name="Client Company"),
        line_items=[
            LineItem(
                description="Laptop",
                quantity="2",
                unit_price="500.00",
                gross_amount="1000.00",
            )
        ],
        subtotal="1000.00",
        tax_amount="100.00",
        total="1100.00",
        currency="USD",
    )

    assert invoice.invoice_number == "INV-001"
    assert invoice.issue_date == date(2026, 11, 20)
    assert invoice.due_date == date(2026, 12, 20)
    assert invoice.vendor.name == "TechVision"
    assert invoice.customer.name == "Client Company"
    assert len(invoice.line_items) == 1
    assert invoice.total == Decimal("1100.00")
    assert invoice.currency == "USD"


def test_invoice_with_missing_optional_fields():
    invoice = Invoice()

    assert invoice.invoice_number is None
    assert invoice.issue_date is None
    assert invoice.vendor is None
    assert invoice.customer is None
    assert invoice.line_items == []
    assert invoice.total is None


def test_invoice_has_independent_line_items():
    first = Invoice()
    second = Invoice()

    first.line_items.append(LineItem(description="Laptop"))

    assert len(first.line_items) == 1
    assert len(second.line_items) == 0


def test_invoice_serialization():
    invoice = Invoice(
        invoice_number="INV-001",
        total="1100.00",
    )

    data = invoice.model_dump(mode="json")

    assert data["invoice_number"] == "INV-001"
    assert data["total"] == "1100.00"

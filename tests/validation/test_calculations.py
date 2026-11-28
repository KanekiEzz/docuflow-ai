from decimal import Decimal

from docuflow.models.invoice import Invoice
from docuflow.models.line_item import LineItem
from docuflow.validation.calculations import (
    calculate_invoice,
    calculate_line_item,
    round_money,
)


def test_calculate_line_item():
    item = LineItem(
        description="Keyboard",
        quantity=Decimal(2),
        unit_price=Decimal(100),
        tax_rate=Decimal(18),
    )

    result, missing = calculate_line_item(item)

    assert result.net_amount == Decimal("200.00")
    assert result.tax_amount == Decimal("36.00")
    assert result.gross_amount == Decimal("236.00")
    assert missing == []


def test_calculate_invoice_with_different_tax_rates():
    invoice = Invoice(
        line_items=[
            LineItem(
                description="Printer",
                quantity=Decimal(2),
                unit_price=Decimal(10),
                tax_rate=Decimal(18),
            ),
            LineItem(
                description="Paper",
                quantity=Decimal(3),
                unit_price=Decimal("6.50"),
                tax_rate=Decimal(5),
            ),
        ]
    )

    result = calculate_invoice(invoice)

    assert result.subtotal == Decimal("39.50")
    assert result.tax_amount == Decimal("4.58")
    assert result.total == Decimal("44.08")
    assert result.issues == []


def test_round_money_uses_half_up():
    assert round_money(Decimal("1.005")) == Decimal("1.01")


def test_invoice_rounds_each_line_before_aggregating():
    invoice = Invoice(
        currency="USD",
        line_items=[
            LineItem(
                description=f"Item {index}",
                quantity=Decimal(1),
                unit_price=Decimal("0.005"),
                tax_rate=Decimal(0),
            )
            for index in range(2)
        ],
    )

    result = calculate_invoice(invoice)

    assert [line.net_amount for line in result.line_items] == [
        Decimal("0.01"),
        Decimal("0.01"),
    ]
    assert result.subtotal == Decimal("0.02")


def test_invoice_rounds_tax_per_line_before_aggregating():
    invoice = Invoice(
        line_items=[
            LineItem(
                description=f"Item {index}",
                quantity=Decimal(1),
                unit_price=Decimal("0.05"),
                tax_rate=Decimal(10),
            )
            for index in range(3)
        ],
    )

    result = calculate_invoice(invoice)

    assert [line.tax_amount for line in result.line_items] == [
        Decimal("0.01"),
        Decimal("0.01"),
        Decimal("0.01"),
    ]
    assert result.tax_amount == Decimal("0.03")
    assert result.total == Decimal("0.18")


def test_fixed_two_decimal_policy_applies_to_zero_decimal_currency():
    invoice = Invoice(
        currency="JPY",
        line_items=[
            LineItem(
                description="Item",
                quantity=Decimal(1),
                unit_price=Decimal("1.005"),
                tax_rate=Decimal(0),
            )
        ],
    )

    result = calculate_invoice(invoice)

    assert result.subtotal == Decimal("1.01")


def test_rounding_preserves_negative_adjustments():
    invoice = Invoice(
        line_items=[
            LineItem(
                description="Credit adjustment",
                quantity=Decimal(1),
                unit_price=Decimal("-1.005"),
                tax_rate=Decimal(10),
            )
        ],
    )

    result = calculate_invoice(invoice)

    assert result.line_items[0].net_amount == Decimal("-1.01")
    assert result.line_items[0].tax_amount == Decimal("-0.10")
    assert result.line_items[0].gross_amount == Decimal("-1.11")


def test_missing_tax_rate_keeps_partial_calculation():
    invoice = Invoice(
        line_items=[
            LineItem(
                description="Monitor",
                quantity=Decimal(2),
                unit_price=Decimal(10),
                tax_rate=None,
            )
        ]
    )

    result = calculate_invoice(invoice)

    assert result.subtotal == Decimal("20.00")
    assert result.tax_amount is None
    assert result.total is None
    assert result.issues[0].missing_fields == ["tax_rate"]


def test_missing_quantity_prevents_net_calculation():
    invoice = Invoice(
        line_items=[
            LineItem(
                description="Mouse",
                quantity=None,
                unit_price=Decimal(10),
                tax_rate=Decimal(18),
            )
        ]
    )

    result = calculate_invoice(invoice)

    assert result.subtotal is None
    assert result.tax_amount is None
    assert result.total is None
    assert result.issues[0].missing_fields == ["quantity"]


def test_empty_invoice_returns_no_totals():
    result = calculate_invoice(Invoice())

    assert result.line_items == []
    assert result.subtotal is None
    assert result.tax_amount is None
    assert result.total is None


def test_calculation_does_not_modify_extracted_values():
    item = LineItem(
        description="Laptop",
        quantity=Decimal(2),
        unit_price=Decimal(100),
        tax_rate=Decimal(18),
        net_amount=Decimal(999),
        gross_amount=Decimal(999),
    )
    invoice = Invoice(line_items=[item])

    result = calculate_invoice(invoice)

    assert result.subtotal == Decimal("200.00")
    assert invoice.line_items[0].net_amount == Decimal(999)
    assert invoice.line_items[0].gross_amount == Decimal(999)

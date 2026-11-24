from decimal import Decimal

import pytest
from pydantic import ValidationError

from docuflow.models.line_item import LineItem


def test_line_item_with_all_fields():
    item = LineItem(
        description="Laptop",
        quantity="2",
        unit_price="500.00",
        tax_rate="10",
        gross_amount="1000.00",
    )

    assert item.description == "Laptop"
    assert item.quantity == Decimal("2")
    assert item.unit_price == Decimal("500.00")
    assert item.tax_rate == Decimal("10")
    assert item.gross_amount == Decimal("1000.00")


def test_line_item_with_optional_fields_missing():
    item = LineItem(description="Laptop")

    assert item.quantity is None
    assert item.unit_price is None
    assert item.tax_rate is None
    assert item.gross_amount is None


def test_line_item_accepts_negative_adjustment():
    item = LineItem(
        description="Credit adjustment",
        quantity="1",
        gross_amount="-100.00",
    )

    assert item.gross_amount == Decimal("-100.00")


def test_line_item_rejects_empty_description():
    with pytest.raises(ValidationError):
        LineItem(description="")


def test_line_item_rejects_missing_description():
    with pytest.raises(ValidationError):
        LineItem()
        
        
        
def test_line_item_with_sku():
    item = LineItem(
        description="Sparkling Water 330ml",
        sku="SUP-WAT-330",
    )

    assert item.sku == "SUP-WAT-330"


def test_line_item_without_sku():
    item = LineItem(description="Sparkling Water 330ml")

    assert item.sku is None
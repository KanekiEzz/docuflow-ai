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
        line_total="1000.00",
    )

    assert item.description == "Laptop"
    assert item.quantity == Decimal("2")
    assert item.unit_price == Decimal("500.00")
    assert item.tax_rate == Decimal("10")
    assert item.line_total == Decimal("1000.00")


def test_line_item_with_optional_fields_missing():
    item = LineItem(description="Laptop")

    assert item.quantity is None
    assert item.unit_price is None
    assert item.tax_rate is None
    assert item.line_total is None


def test_line_item_accepts_negative_adjustment():
    item = LineItem(
        description="Credit adjustment",
        quantity="1",
        line_total="-100.00",
    )

    assert item.line_total == Decimal("-100.00")


def test_line_item_rejects_empty_description():
    with pytest.raises(ValidationError):
        LineItem(description="")


def test_line_item_rejects_missing_description():
    with pytest.raises(ValidationError):
        LineItem()
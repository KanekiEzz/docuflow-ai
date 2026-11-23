
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP

from docuflow.models.invoice import Invoice
from docuflow.models.line_item import LineItem


CENT = Decimal("0.01")
HUNDRED = Decimal("100")


def round_money(value: Decimal) -> Decimal:
    """Round a monetary value to two decimal places."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class CalculatedLineItem:
    net_amount: Decimal | None = None
    tax_amount: Decimal | None = None
    gross_amount: Decimal | None = None


@dataclass
class CalculationIssue:
    line_number: int
    missing_fields: list[str] = field(default_factory=list)


@dataclass
class InvoiceCalculation:
    line_items: list[CalculatedLineItem]
    subtotal: Decimal | None
    tax_amount: Decimal | None
    total: Decimal | None
    issues: list[CalculationIssue] = field(default_factory=list)


def calculate_line_item(item: LineItem) -> tuple[CalculatedLineItem, list[str]]:
    """Calculate expected amounts for one invoice line."""
    result = CalculatedLineItem()
    missing_fields = []

    if item.quantity is None:
        missing_fields.append("quantity")

    if item.unit_price is None:
        missing_fields.append("unit_price")

    if item.tax_rate is None:
        missing_fields.append("tax_rate")

    if item.quantity is not None and item.unit_price is not None:
        result.net_amount = round_money(item.quantity * item.unit_price)

    if result.net_amount is not None and item.tax_rate is not None:
        result.tax_amount = round_money(
            result.net_amount * item.tax_rate / HUNDRED
        )
        result.gross_amount = round_money(
            result.net_amount + result.tax_amount
        )

    return result, missing_fields


def _sum_if_complete(values: list[Decimal | None]) -> Decimal | None:
    """Return a total only when every line has a calculated value."""
    if not values or any(value is None for value in values):
        return None

    return round_money(sum(values, Decimal("0")))


def calculate_invoice(invoice: Invoice) -> InvoiceCalculation:
    """Calculate expected invoice totals without modifying extracted data."""
    calculated_lines = []
    issues = []

    for index, item in enumerate(invoice.line_items, start=1):
        calculated, missing_fields = calculate_line_item(item)
        calculated_lines.append(calculated)

        if missing_fields:
            issues.append(
                CalculationIssue(
                    line_number=index,
                    missing_fields=missing_fields,
                )
            )

    subtotal = _sum_if_complete(
        [line.net_amount for line in calculated_lines]
    )
    tax_amount = _sum_if_complete(
        [line.tax_amount for line in calculated_lines]
    )
    total = _sum_if_complete(
        [line.gross_amount for line in calculated_lines]
    )

    return InvoiceCalculation(
        line_items=calculated_lines,
        subtotal=subtotal,
        tax_amount=tax_amount,
        total=total,
        issues=issues,
    )

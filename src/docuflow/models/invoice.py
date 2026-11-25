from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from docuflow.models.line_item import LineItem
from docuflow.models.party import Party


class Invoice(BaseModel):
    invoice_number: str | None = None
    purchase_order_number: str | None = None
    issue_date: date | None = None
    due_date: date | None = None

    vendor: Party | None = None
    customer: Party | None = None

    line_items: list[LineItem] = Field(default_factory=list)

    subtotal: Decimal | None = None
    tax_amount: Decimal | None = None
    total: Decimal | None = None
    currency: str | None = None

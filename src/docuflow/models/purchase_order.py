from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from docuflow.models.line_item import LineItem
from docuflow.models.party import Party


class PurchaseOrder(BaseModel):
    po_number: str | None = None
    po_date: date | None = None
    delivery_date: date | None = None

    supplier: Party | None = None
    buyer: Party | None = None

    line_items: list[LineItem] = Field(default_factory=list)

    subtotal: Decimal | None = None
    tax_amount: Decimal | None = None
    total: Decimal | None = None
    currency: str | None = None

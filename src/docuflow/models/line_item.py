from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class LineItem(BaseModel):
    description: str = Field(min_length=1)
    sku: str | None = None
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    tax_rate: Decimal | None = None
    net_amount: Decimal | None = None
    gross_amount: Decimal | None = None

    # @field_validator("quantity", "unit_price", "tax_rate", "gross_amount")
    # @classmethod
    # def validate_non_negative(cls, value: Decimal | None) -> Decimal | None:
    #     if value is not None and value < 0:
    #         raise ValueError("Value cannot be negative.")
    #     return value
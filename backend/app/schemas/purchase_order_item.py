"""Request and response shapes for purchase order lines."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PurchaseOrderItemCreate(BaseModel):
    product_code: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit_price: Decimal = Field(ge=0, max_digits=14, decimal_places=2)

    @field_validator("product_code", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class PurchaseOrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_code: str
    description: str
    quantity: Decimal
    unit_price: Decimal
    total_price: Decimal

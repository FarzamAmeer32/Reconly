"""Request and response shapes for received goods."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GoodsReceiptItemCreate(BaseModel):
    product_code: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=500)
    received_quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)

    @field_validator("product_code", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class GoodsReceiptCreate(BaseModel):
    receipt_number: str = Field(min_length=1, max_length=100)
    purchase_order_id: int = Field(gt=0)
    received_date: date
    items: list[GoodsReceiptItemCreate] = Field(min_length=1, max_length=100)

    @field_validator("receipt_number")
    @classmethod
    def strip_receipt_number(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Receipt number cannot be blank.")
        return value


class GoodsReceiptItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_code: str
    description: str
    received_quantity: Decimal


class GoodsReceiptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_number: str
    purchase_order_id: int
    received_date: date
    status: str
    created_at: datetime
    items: list[GoodsReceiptItemRead] = Field(default_factory=list)

"""Request and response shapes for purchase orders."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PurchaseOrderStatus = Literal["open", "partially_received", "received", "closed", "cancelled"]


class PurchaseOrderCreate(BaseModel):
    po_number: str = Field(min_length=1, max_length=80)
    vendor_id: int = Field(gt=0)
    order_date: date
    status: PurchaseOrderStatus = "open"
    currency: str = Field(default="USD", pattern=r"^[A-Za-z]{3}$")

    @field_validator("po_number")
    @classmethod
    def strip_po_number(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Purchase order number cannot be blank.")
        return value

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, value: str) -> str:
        return value.upper()


class PurchaseOrderUpdate(BaseModel):
    po_number: str | None = Field(default=None, min_length=1, max_length=80)
    vendor_id: int | None = Field(default=None, gt=0)
    order_date: date | None = None
    status: PurchaseOrderStatus | None = None

    @field_validator("po_number", mode="before")
    @classmethod
    def validate_optional_po_number(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Purchase order number cannot be null.")
        value = value.strip()
        if not value:
            raise ValueError("Purchase order number cannot be blank.")
        return value

    @model_validator(mode="after")
    def require_a_change(self) -> "PurchaseOrderUpdate":
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        if any(value is None for value in self.model_dump(exclude_unset=True).values()):
            raise ValueError("Update fields cannot be null.")
        return self


class PurchaseOrderRead(BaseModel):
    id: int
    po_number: str
    vendor_id: int
    order_date: date
    status: PurchaseOrderStatus
    currency: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

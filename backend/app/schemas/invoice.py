"""Shapes used for invoice extraction and API responses."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ExtractedInvoiceItem(BaseModel):
    product_code: str | None = Field(default=None, max_length=100)
    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    line_total: Decimal | None = None


class InvoiceExtraction(BaseModel):
    """Fields the model may find, with missing fields left for a person to review."""

    supplier_name: str | None = None
    invoice_number: str | None = None
    purchase_order_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    subtotal: Decimal | None = None
    tax: Decimal | None = None
    total: Decimal | None = None
    items: list[ExtractedInvoiceItem] = Field(default_factory=list)
    review_notes: list[str] = Field(default_factory=list)


class InvoiceItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_code: str | None
    description: str
    quantity: Decimal | None
    unit_price: Decimal | None
    line_total: Decimal | None


class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_name: str | None
    invoice_number: str | None
    purchase_order_number: str | None
    vendor_id: int | None
    purchase_order_id: int | None
    invoice_date: date | None
    due_date: date | None
    currency: str | None
    subtotal: Decimal | None
    tax: Decimal | None
    total: Decimal | None
    status: str
    review_notes: str | None
    created_at: datetime
    items: list[InvoiceItemResponse] = Field(default_factory=list)

"""Save checked invoice fields and their line items."""

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db.models import Invoice, InvoiceItem
from app.schemas.invoice import InvoiceExtraction


def apply_extraction(db: Session, invoice: Invoice, extracted: InvoiceExtraction) -> None:
    """Replace extracted fields and items. The caller decides when to commit."""
    invoice.supplier_name = extracted.supplier_name
    invoice.invoice_number = extracted.invoice_number
    invoice.purchase_order_number = extracted.purchase_order_number
    invoice.invoice_date = extracted.invoice_date
    invoice.due_date = extracted.due_date
    invoice.currency = extracted.currency.upper() if extracted.currency else None
    invoice.subtotal = extracted.subtotal
    invoice.tax = extracted.tax
    invoice.total = extracted.total
    invoice.review_notes = "; ".join(extracted.review_notes) or None
    required = all([invoice.supplier_name, invoice.invoice_number, invoice.invoice_date, invoice.total])
    invoice.status = "extracted" if required and not extracted.review_notes else "needs_review"

    # A retry must not duplicate items already saved for this invoice.
    db.execute(delete(InvoiceItem).where(InvoiceItem.invoice_id == invoice.id))
    db.add_all([
        InvoiceItem(
            invoice_id=invoice.id,
            product_code=item.product_code,
            description=item.description,
            quantity=item.quantity,
            unit_price=item.unit_price,
            line_total=item.line_total,
        )
        for item in extracted.items
    ])

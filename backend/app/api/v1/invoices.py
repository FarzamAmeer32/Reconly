"""Upload invoices, save extracted data, and show a user's own invoices."""

import logging
from pathlib import Path
from collections.abc import Callable
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Invoice, InvoiceItem, User
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.invoice import InvoiceExtraction, InvoiceResponse
from app.services.invoice_extraction import GroqInvoiceExtractor, InvoiceExtractor, read_pdf_text

router = APIRouter(prefix="/invoices", tags=["invoices"])
logger = logging.getLogger(__name__)
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def get_invoice_extractor() -> Callable[[], InvoiceExtractor]:
    """Return a provider factory so file checks happen before the GroqCloud client is made."""

    return GroqInvoiceExtractor


@router.post("/upload", response_model=InvoiceResponse, status_code=status.HTTP_201_CREATED)
def upload_invoice(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    extractor_factory: Callable[[], InvoiceExtractor] = Depends(get_invoice_extractor),
) -> Invoice:
    """Save a PDF, extract its fields, then return it for review."""

    if file.content_type != "application/pdf" or Path(file.filename or "").suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Upload a PDF file.")

    pdf_bytes = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(pdf_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The PDF must be 10 MB or smaller.")
    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.")

    target_dir = Path(settings.invoice_upload_dir) / str(current_user.id)
    target_dir.mkdir(parents=True, exist_ok=True)
    saved_path = target_dir / f"{uuid4()}.pdf"
    saved_path.write_bytes(pdf_bytes)

    invoice = Invoice(owner_user_id=current_user.id, document_path=str(saved_path))
    db.add(invoice)
    try:
        db.commit()
    except Exception:
        db.rollback()
        saved_path.unlink(missing_ok=True)
        raise

    try:
        # No database query happens here until OCR and GroqCloud have finished, so the
        # connection can be returned to the pool while those slower steps run.
        document_text = read_pdf_text(pdf_bytes)
        # Create the network client only after the upload has passed local PDF checks.
        extracted: InvoiceExtraction = extractor_factory().extract(document_text)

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
        has_required_fields = all(
            [invoice.supplier_name, invoice.invoice_number, invoice.invoice_date, invoice.total]
        )
        invoice.status = "extracted" if has_required_fields and not extracted.review_notes else "needs_review"
        db.add_all(
            [
                InvoiceItem(
                    invoice_id=invoice.id,
                    product_code=item.product_code,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    line_total=item.line_total,
                )
                for item in extracted.items
            ]
        )
        db.commit()
    except Exception as exc:
        # Save a simple status after slow work fails; never leave the invoice stuck as processing.
        db.rollback()
        logger.warning("Invoice %s extraction failed (%s)", invoice.id, type(exc).__name__)
        invoice.status = "needs_review"
        invoice.review_notes = "Automatic extraction failed. Please review the invoice manually."
        db.add(invoice)
        db.commit()

    db.refresh(invoice)
    invoice.items = list(
        db.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id == invoice.id))
    )
    return invoice


@router.get("", response_model=list[InvoiceResponse])
def list_invoices(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Invoice]:
    return list(
        db.scalars(
            select(Invoice)
            .where(Invoice.owner_user_id == current_user.id)
            .order_by(Invoice.created_at.desc())
        )
    )


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Invoice:
    invoice = db.scalar(
        select(Invoice).where(
            Invoice.id == invoice_id, Invoice.owner_user_id == current_user.id
        )
    )
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    invoice.items = list(
        db.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id == invoice.id))
    )
    return invoice

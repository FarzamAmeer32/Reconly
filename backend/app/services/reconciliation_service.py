"""Load an invoice and its records, then save a deterministic comparison."""

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models import (
    GoodsReceipt,
    GoodsReceiptItem,
    Invoice,
    InvoiceItem,
    PurchaseOrder,
    PurchaseOrderItem,
    ReconciliationIssue,
    ReconciliationResult,
    Vendor,
)
from app.services.reconciliation_engine import (
    MatchLine,
    ReconciliationInput,
    reconcile,
)


def _clean(value: str | None) -> str:
    return " ".join((value or "").casefold().split())


def _to_line(
    *,
    product_code: str | None,
    description: str,
    quantity: Decimal,
    unit_price: Decimal | None = None,
    line_total: Decimal | None = None,
) -> MatchLine:
    return MatchLine(product_code, description, quantity, unit_price, line_total)


def _get_owned_invoice(db: Session, owner_user_id: int, invoice_id: int) -> Invoice:
    invoice = db.scalar(
        select(Invoice).where(
            Invoice.id == invoice_id,
            Invoice.owner_user_id == owner_user_id,
        )
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    return invoice


def get_latest_result(db: Session, owner_user_id: int, invoice_id: int) -> ReconciliationResult:
    """Return the newest comparison, while checking invoice ownership first."""

    _get_owned_invoice(db, owner_user_id, invoice_id)
    result = db.scalar(
        select(ReconciliationResult)
        .where(ReconciliationResult.invoice_id == invoice_id)
        .order_by(ReconciliationResult.created_at.desc(), ReconciliationResult.id.desc())
        .limit(1)
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This invoice has not been reconciled yet.",
        )
    result.issues = list(
        db.scalars(
            select(ReconciliationIssue)
            .where(ReconciliationIssue.reconciliation_id == result.id)
            .order_by(ReconciliationIssue.id)
        )
    )
    return result


def reconcile_invoice(db: Session, owner_user_id: int, invoice_id: int) -> ReconciliationResult:
    """Match one invoice to its vendor, PO, received goods, and possible duplicate."""

    invoice = _get_owned_invoice(db, owner_user_id, invoice_id)
    if not invoice.invoice_number or not invoice.supplier_name:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The invoice needs a supplier name and invoice number before matching.",
        )

    vendors = list(db.scalars(select(Vendor).where(Vendor.owner_user_id == owner_user_id)))
    vendor = next(
        (item for item in vendors if _clean(item.name) == _clean(invoice.supplier_name)),
        None,
    )
    purchase_order = None
    if invoice.purchase_order_number:
        purchase_order = db.scalar(
            select(PurchaseOrder).where(
                PurchaseOrder.owner_user_id == owner_user_id,
                func.lower(func.trim(PurchaseOrder.po_number))
                == invoice.purchase_order_number.strip().casefold(),
            )
        )

    po_vendor = db.get(Vendor, purchase_order.vendor_id) if purchase_order else None
    invoice_items = list(
        db.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id == invoice.id))
    )
    po_items = (
        list(
            db.scalars(
                select(PurchaseOrderItem).where(
                    PurchaseOrderItem.purchase_order_id == purchase_order.id
                )
            )
        )
        if purchase_order
        else []
    )
    receipts = (
        list(
            db.scalars(
                select(GoodsReceipt).where(
                    GoodsReceipt.owner_user_id == owner_user_id,
                    GoodsReceipt.purchase_order_id == purchase_order.id,
                )
            )
        )
        if purchase_order
        else []
    )
    receipt_ids = [receipt.id for receipt in receipts]
    receipt_items = (
        list(
            db.scalars(
                select(GoodsReceiptItem).where(
                    GoodsReceiptItem.goods_receipt_id.in_(receipt_ids)
                )
            )
        )
        if receipt_ids
        else []
    )
    duplicate_filters = [
        func.lower(func.trim(Invoice.supplier_name)) == invoice.supplier_name.strip().casefold()
    ]
    if vendor:
        duplicate_filters.append(Invoice.vendor_id == vendor.id)
    duplicate_exists = db.scalar(
        select(Invoice.id)
        .where(
            Invoice.owner_user_id == owner_user_id,
            Invoice.id != invoice.id,
            func.lower(func.trim(Invoice.invoice_number)) == invoice.invoice_number.strip().casefold(),
            or_(*duplicate_filters),
        )
        .limit(1)
    ) is not None

    outcome = reconcile(
        ReconciliationInput(
            supplier_name=invoice.supplier_name,
            invoice_number=invoice.invoice_number,
            invoice_po_number=invoice.purchase_order_number,
            invoice_currency=invoice.currency,
            invoice_subtotal=invoice.subtotal,
            invoice_tax=invoice.tax,
            invoice_total=invoice.total,
            invoice_items=[
                _to_line(
                    product_code=item.product_code,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    line_total=item.line_total,
                )
                for item in invoice_items
            ],
            vendor_name=vendor.name if vendor else None,
            po_number=purchase_order.po_number if purchase_order else None,
            po_vendor_name=po_vendor.name if po_vendor else None,
            po_currency=purchase_order.currency if purchase_order else None,
            po_items=[
                _to_line(
                    product_code=item.product_code,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    line_total=item.total_price,
                )
                for item in po_items
            ],
            received_items=[
                _to_line(
                    product_code=item.product_code,
                    description=item.description,
                    quantity=item.received_quantity,
                )
                for item in receipt_items
            ],
            is_duplicate=duplicate_exists,
        )
    )

    # Keep the detected links for the next screen and for later review.
    invoice.vendor_id = vendor.id if vendor else None
    invoice.purchase_order_id = purchase_order.id if purchase_order else None
    result = ReconciliationResult(
        invoice_id=invoice.id,
        status=outcome.status,
        match_score=outcome.match_score,
        summary=outcome.summary,
    )
    db.add(result)
    db.flush()
    db.add_all(
        [
            ReconciliationIssue(
                reconciliation_id=result.id,
                issue_type=issue.issue_type,
                severity=issue.severity,
                description=issue.description,
                expected_value=issue.expected_value,
                actual_value=issue.actual_value,
            )
            for issue in outcome.issues
        ]
    )
    db.commit()
    db.refresh(result)
    result.issues = list(
        db.scalars(
            select(ReconciliationIssue)
            .where(ReconciliationIssue.reconciliation_id == result.id)
            .order_by(ReconciliationIssue.id)
        )
    )
    return result

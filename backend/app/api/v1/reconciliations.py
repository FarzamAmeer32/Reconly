"""Run and read invoice reconciliation for signed-in users."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.models import ReconciliationResult, User
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.reconciliation import ReconciliationRead
from app.services import reconciliation_service

router = APIRouter(prefix="/invoices", tags=["reconciliation"])


@router.post(
    "/{invoice_id}/reconcile",
    response_model=ReconciliationRead,
    status_code=status.HTTP_201_CREATED,
)
def run_reconciliation(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReconciliationResult:
    """Compare the invoice against its PO, vendor, and goods receipt records."""

    return reconciliation_service.reconcile_invoice(db, current_user.id, invoice_id)


@router.get("/{invoice_id}/reconciliation", response_model=ReconciliationRead)
def read_reconciliation(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReconciliationResult:
    """Read the latest saved comparison for an invoice."""

    return reconciliation_service.get_latest_result(db, current_user.id, invoice_id)

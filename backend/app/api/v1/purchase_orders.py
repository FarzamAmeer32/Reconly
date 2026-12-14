"""Protected purchase order create, read, update, and delete routes."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.db.models import PurchaseOrder, User
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.purchase_order import PurchaseOrderCreate, PurchaseOrderRead, PurchaseOrderUpdate
from app.services import purchase_order_service

router = APIRouter(prefix="/purchase-orders", tags=["purchase orders"])


@router.post("", response_model=PurchaseOrderRead, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    data: PurchaseOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PurchaseOrder:
    return purchase_order_service.create_purchase_order(db, current_user.id, data)


@router.get("", response_model=list[PurchaseOrderRead])
def read_purchase_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PurchaseOrder]:
    return purchase_order_service.list_purchase_orders(db, current_user.id)


@router.get("/{order_id}", response_model=PurchaseOrderRead)
def read_purchase_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PurchaseOrder:
    return purchase_order_service.get_purchase_order(db, current_user.id, order_id)


@router.patch("/{order_id}", response_model=PurchaseOrderRead)
def edit_purchase_order(
    order_id: int,
    data: PurchaseOrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PurchaseOrder:
    return purchase_order_service.update_purchase_order(db, current_user.id, order_id, data)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_purchase_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    purchase_order_service.delete_purchase_order(db, current_user.id, order_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

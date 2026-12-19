"""Protected purchase order create, read, update, and delete routes."""

from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import PurchaseOrder, PurchaseOrderItem, User
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.purchase_order import (
    PurchaseOrderCreate,
    PurchaseOrderRead,
    PurchaseOrderUpdate,
)
from app.schemas.purchase_order_item import PurchaseOrderItemCreate, PurchaseOrderItemRead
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


@router.post(
    "/{order_id}/items",
    response_model=PurchaseOrderItemRead,
    status_code=status.HTTP_201_CREATED,
)
def add_purchase_order_item(
    order_id: int,
    data: PurchaseOrderItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PurchaseOrderItem:
    """Add an ordered line to one of the user's purchase orders."""

    purchase_order_service.get_purchase_order(db, current_user.id, order_id)
    total_price = (data.quantity * data.unit_price).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    item = PurchaseOrderItem(
        purchase_order_id=order_id,
        total_price=total_price,
        **data.model_dump(),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/{order_id}/items", response_model=list[PurchaseOrderItemRead])
def list_purchase_order_items(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PurchaseOrderItem]:
    """Show the lines for one of the user's purchase orders."""

    purchase_order_service.get_purchase_order(db, current_user.id, order_id)
    return list(
        db.scalars(
            select(PurchaseOrderItem)
            .where(PurchaseOrderItem.purchase_order_id == order_id)
            .order_by(PurchaseOrderItem.id)
        )
    )

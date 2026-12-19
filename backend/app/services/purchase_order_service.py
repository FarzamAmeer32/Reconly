"""Create and manage purchase orders owned by the signed-in user."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import PurchaseOrder, Vendor
from app.schemas.purchase_order import PurchaseOrderCreate, PurchaseOrderUpdate


def _require_owned_vendor(db: Session, owner_user_id: int, vendor_id: int) -> None:
    statement = select(Vendor.id).where(
        Vendor.id == vendor_id,
        Vendor.owner_user_id == owner_user_id,
    )
    if db.scalar(statement) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found.")


def list_purchase_orders(db: Session, owner_user_id: int) -> list[PurchaseOrder]:
    statement = (
        select(PurchaseOrder)
        .where(PurchaseOrder.owner_user_id == owner_user_id)
        .order_by(PurchaseOrder.id)
    )
    return list(db.scalars(statement).all())


def get_purchase_order(db: Session, owner_user_id: int, order_id: int) -> PurchaseOrder:
    statement = select(PurchaseOrder).where(
        PurchaseOrder.id == order_id,
        PurchaseOrder.owner_user_id == owner_user_id,
    )
    order = db.scalar(statement)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase order not found.",
        )
    return order


def create_purchase_order(
    db: Session,
    owner_user_id: int,
    data: PurchaseOrderCreate,
) -> PurchaseOrder:
    _require_owned_vendor(db, owner_user_id, data.vendor_id)
    values = data.model_dump()
    values["currency"] = values["currency"].upper()
    order = PurchaseOrder(owner_user_id=owner_user_id, **values)
    db.add(order)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That purchase order number is already in use in your account.",
        ) from error
    db.refresh(order)
    return order


def update_purchase_order(
    db: Session,
    owner_user_id: int,
    order_id: int,
    data: PurchaseOrderUpdate,
) -> PurchaseOrder:
    order = get_purchase_order(db, owner_user_id, order_id)
    changes = data.model_dump(exclude_unset=True)
    if "vendor_id" in changes:
        _require_owned_vendor(db, owner_user_id, changes["vendor_id"])
    for field, value in changes.items():
        setattr(order, field, value)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That purchase order number is already in use in your account.",
        ) from error
    db.refresh(order)
    return order


def delete_purchase_order(db: Session, owner_user_id: int, order_id: int) -> None:
    order = get_purchase_order(db, owner_user_id, order_id)
    db.delete(order)
    db.commit()

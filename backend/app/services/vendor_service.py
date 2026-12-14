"""Create and manage vendors owned by the signed-in user."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Vendor
from app.schemas.vendor import VendorCreate, VendorUpdate


def list_vendors(db: Session, owner_user_id: int) -> list[Vendor]:
    statement = select(Vendor).where(Vendor.owner_user_id == owner_user_id).order_by(Vendor.id)
    return list(db.scalars(statement).all())


def get_vendor(db: Session, owner_user_id: int, vendor_id: int) -> Vendor:
    statement = select(Vendor).where(
        Vendor.id == vendor_id,
        Vendor.owner_user_id == owner_user_id,
    )
    vendor = db.scalar(statement)
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found.")
    return vendor


def create_vendor(db: Session, owner_user_id: int, data: VendorCreate) -> Vendor:
    vendor = Vendor(
        owner_user_id=owner_user_id,
        name=data.name,
        vendor_code=data.vendor_code,
        email=str(data.email).lower() if data.email else None,
    )
    db.add(vendor)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That vendor code is already in use in your account.",
        ) from error
    db.refresh(vendor)
    return vendor


def update_vendor(
    db: Session,
    owner_user_id: int,
    vendor_id: int,
    data: VendorUpdate,
) -> Vendor:
    vendor = get_vendor(db, owner_user_id, vendor_id)
    changes = data.model_dump(exclude_unset=True)
    if "email" in changes and changes["email"] is not None:
        changes["email"] = str(changes["email"]).lower()
    for field, value in changes.items():
        setattr(vendor, field, value)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That vendor code is already in use in your account.",
        ) from error
    db.refresh(vendor)
    return vendor


def delete_vendor(db: Session, owner_user_id: int, vendor_id: int) -> None:
    vendor = get_vendor(db, owner_user_id, vendor_id)
    db.delete(vendor)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This vendor is linked to a purchase order and cannot be deleted.",
        ) from error

"""Protected vendor create, read, update, and delete routes."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.db.models import User, Vendor
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.vendor import VendorCreate, VendorRead, VendorUpdate
from app.services import vendor_service

router = APIRouter(prefix="/vendors", tags=["vendors"])


@router.post("", response_model=VendorRead, status_code=status.HTTP_201_CREATED)
def create_vendor(
    data: VendorCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Vendor:
    return vendor_service.create_vendor(db, current_user.id, data)


@router.get("", response_model=list[VendorRead])
def read_vendors(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Vendor]:
    return vendor_service.list_vendors(db, current_user.id)


@router.get("/{vendor_id}", response_model=VendorRead)
def read_vendor(
    vendor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Vendor:
    return vendor_service.get_vendor(db, current_user.id, vendor_id)


@router.patch("/{vendor_id}", response_model=VendorRead)
def edit_vendor(
    vendor_id: int,
    data: VendorUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Vendor:
    return vendor_service.update_vendor(db, current_user.id, vendor_id, data)


@router.delete("/{vendor_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_vendor(
    vendor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    vendor_service.delete_vendor(db, current_user.id, vendor_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

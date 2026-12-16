"""Save and list receipt notes entered by the signed-in company user."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import GoodsReceipt, GoodsReceiptItem, User
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.goods_receipt import GoodsReceiptCreate, GoodsReceiptRead
from app.services.purchase_order_service import get_purchase_order

router = APIRouter(prefix="/goods-receipts", tags=["goods receipts"])


@router.post("", response_model=GoodsReceiptRead, status_code=status.HTTP_201_CREATED)
def create_goods_receipt(
    data: GoodsReceiptCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GoodsReceipt:
    """Record the quantities the company has received against a PO."""

    get_purchase_order(db, current_user.id, data.purchase_order_id)
    receipt = GoodsReceipt(
        owner_user_id=current_user.id,
        purchase_order_id=data.purchase_order_id,
        receipt_number=data.receipt_number,
        received_date=data.received_date,
    )
    db.add(receipt)
    db.flush()
    db.add_all(
        [
            GoodsReceiptItem(goods_receipt_id=receipt.id, **item.model_dump())
            for item in data.items
        ]
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That goods receipt number is already in use in your account.",
        ) from exc
    db.refresh(receipt)
    receipt.items = list(
        db.scalars(
            select(GoodsReceiptItem).where(GoodsReceiptItem.goods_receipt_id == receipt.id)
        )
    )
    return receipt


@router.get("", response_model=list[GoodsReceiptRead])
def list_goods_receipts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[GoodsReceipt]:
    """List this user's receipts with their received line quantities."""

    receipts = list(
        db.scalars(
            select(GoodsReceipt)
            .where(GoodsReceipt.owner_user_id == current_user.id)
            .order_by(GoodsReceipt.received_date.desc())
        )
    )
    receipt_ids = [receipt.id for receipt in receipts]
    items_by_receipt: dict[int, list[GoodsReceiptItem]] = {receipt_id: [] for receipt_id in receipt_ids}
    if receipt_ids:
        for item in db.scalars(
            select(GoodsReceiptItem).where(GoodsReceiptItem.goods_receipt_id.in_(receipt_ids))
        ):
            items_by_receipt[item.goods_receipt_id].append(item)
    for receipt in receipts:
        receipt.items = items_by_receipt[receipt.id]
    return receipts

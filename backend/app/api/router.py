"""Join the versioned API route groups."""

from fastapi import APIRouter

from app.api.v1 import auth, goods_receipts, invoices, purchase_orders, reconciliations, vendors, workflows

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(vendors.router)
api_router.include_router(purchase_orders.router)
api_router.include_router(invoices.router)
api_router.include_router(goods_receipts.router)
api_router.include_router(reconciliations.router)
api_router.include_router(workflows.router)

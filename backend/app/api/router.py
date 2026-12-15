"""Join the versioned API route groups."""

from fastapi import APIRouter

from app.api.v1 import auth, invoices, purchase_orders, vendors

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(vendors.router)
api_router.include_router(purchase_orders.router)
api_router.include_router(invoices.router)

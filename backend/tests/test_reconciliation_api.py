"""API tests for storing receipts and running reconciliation."""

from datetime import date
from decimal import Decimal

import fitz

from app.api.v1.invoices import get_invoice_extractor
from app.core.config import settings
from app.schemas.invoice import ExtractedInvoiceItem, InvoiceExtraction


class FixedExtractor:
    def extract(self, document_text: str) -> InvoiceExtraction:
        return InvoiceExtraction(
            supplier_name="Northwind Supplies",
            invoice_number="INV-100",
            purchase_order_number="PO-100",
            invoice_date=date(2026, 12, 15),
            currency="USD",
            total=Decimal("20.00"),
            items=[
                ExtractedInvoiceItem(
                    product_code="SKU-1",
                    description="Paper",
                    quantity=Decimal("2"),
                    unit_price=Decimal("10.00"),
                    line_total=Decimal("20.00"),
                )
            ],
        )


def make_pdf() -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Invoice INV-100 PO-100 Northwind Supplies")
    content = document.tobytes()
    document.close()
    return content


def register_and_get_headers(client, email: str = "recon@example.com") -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={
            "name": "recon user",
            "email": email,
            "password": "a-strong-password-123",
        },
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "a-strong-password-123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_three_way_match_and_duplicate_detection(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "invoice_upload_dir", str(tmp_path))
    client.app.dependency_overrides[get_invoice_extractor] = lambda: FixedExtractor
    headers = register_and_get_headers(client)

    vendor_response = client.post(
        "/api/v1/vendors",
        headers=headers,
        json={"name": "Northwind Supplies", "vendor_code": "NW-1"},
    )
    assert vendor_response.status_code == 201
    po_response = client.post(
        "/api/v1/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-100",
            "vendor_id": vendor_response.json()["id"],
            "order_date": "2026-12-01",
            "currency": "USD",
        },
    )
    assert po_response.status_code == 201
    order_id = po_response.json()["id"]
    line_response = client.post(
        f"/api/v1/purchase-orders/{order_id}/items",
        headers=headers,
        json={"product_code": "SKU-1", "description": "Paper", "quantity": 3, "unit_price": 10},
    )
    assert line_response.status_code == 201
    receipt_response = client.post(
        "/api/v1/goods-receipts",
        headers=headers,
        json={
            "receipt_number": "GRN-100",
            "purchase_order_id": order_id,
            "received_date": "2026-12-10",
            "items": [
                {"product_code": "SKU-1", "description": "Paper", "received_quantity": 2}
            ],
        },
    )
    assert receipt_response.status_code == 201
    assert receipt_response.json()["items"][0]["received_quantity"] == "2.000"

    invoice_response = client.post(
        "/api/v1/invoices/upload",
        headers=headers,
        files={"file": ("invoice.pdf", make_pdf(), "application/pdf")},
    )
    assert invoice_response.status_code == 201
    invoice_id = invoice_response.json()["id"]
    match_response = client.post(f"/api/v1/invoices/{invoice_id}/reconcile", headers=headers)
    assert match_response.status_code == 201
    assert match_response.json()["status"] == "matched"
    assert match_response.json()["match_score"] == 100
    latest_response = client.get(
        f"/api/v1/invoices/{invoice_id}/reconciliation", headers=headers
    )
    assert latest_response.status_code == 200
    assert latest_response.json()["id"] == match_response.json()["id"]
    other_user = register_and_get_headers(client, "other-recon@example.com")
    assert (
        client.get(
            f"/api/v1/invoices/{invoice_id}/reconciliation", headers=other_user
        ).status_code
        == 404
    )

    duplicate_upload = client.post(
        "/api/v1/invoices/upload",
        headers=headers,
        files={"file": ("invoice-copy.pdf", make_pdf(), "application/pdf")},
    )
    duplicate_id = duplicate_upload.json()["id"]
    duplicate_response = client.post(
        f"/api/v1/invoices/{duplicate_id}/reconcile", headers=headers
    )
    assert duplicate_response.json()["status"] == "duplicate"
    assert "duplicate_invoice" in {
        issue["issue_type"] for issue in duplicate_response.json()["issues"]
    }


def test_goods_receipt_rejects_another_users_purchase_order(client) -> None:
    first_user = register_and_get_headers(client)
    client.post(
        "/api/v1/auth/register",
        json={"name": "other", "email": "other-recon@example.com", "password": "a-strong-password-123"},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "other-recon@example.com", "password": "a-strong-password-123"},
    )
    second_user = {"Authorization": f"Bearer {login.json()['access_token']}"}
    vendor = client.post(
        "/api/v1/vendors",
        headers=first_user,
        json={"name": "Supplier", "vendor_code": "V1"},
    ).json()
    order = client.post(
        "/api/v1/purchase-orders",
        headers=first_user,
        json={"po_number": "PO-foreign", "vendor_id": vendor["id"], "order_date": "2026-12-01"},
    ).json()

    response = client.post(
        "/api/v1/goods-receipts",
        headers=second_user,
        json={
            "receipt_number": "GRN-foreign",
            "purchase_order_id": order["id"],
            "received_date": "2026-12-10",
            "items": [
                {"product_code": "SKU-1", "description": "Part", "received_quantity": 1}
            ],
        },
    )
    assert response.status_code == 404

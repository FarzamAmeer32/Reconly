"""Tests for PDF uploads, extracted invoice data, and owner-only access."""

from datetime import date
from decimal import Decimal

import fitz

from app.api.v1.invoices import get_invoice_extractor
from app.core.config import settings
from app.schemas.invoice import ExtractedInvoiceItem, InvoiceExtraction


class FakeInvoiceExtractor:
    """Return fixed values so tests do not call GroqCloud or spend API credits."""

    def extract(self, document_text: str) -> InvoiceExtraction:
        assert "Invoice" in document_text
        return InvoiceExtraction(
            supplier_name="Northwind Supplies",
            invoice_number="INV-100",
            invoice_date=date(2026, 12, 1),
            currency="USD",
            total=Decimal("25.00"),
            items=[
                ExtractedInvoiceItem(
                    description="Paper", quantity=Decimal("1"), line_total=Decimal("25.00")
                )
            ],
        )


def make_pdf() -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Invoice INV-100 from Northwind Supplies total USD 25.00")
    content = document.tobytes()
    document.close()
    return content


def register_and_get_headers(client, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"name": email.split("@")[0], "email": email, "password": "a-strong-password-123"},
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "a-strong-password-123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_upload_extracts_invoice_and_hides_it_from_other_users(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "invoice_upload_dir", str(tmp_path))
    client.app.dependency_overrides[get_invoice_extractor] = lambda: FakeInvoiceExtractor
    owner = register_and_get_headers(client, "invoice-owner@example.com")
    other = register_and_get_headers(client, "invoice-other@example.com")

    response = client.post(
        "/api/v1/invoices/upload",
        headers=owner,
        files={"file": ("bill.pdf", make_pdf(), "application/pdf")},
    )

    assert response.status_code == 201
    invoice = response.json()
    assert invoice["supplier_name"] == "Northwind Supplies"
    assert invoice["invoice_number"] == "INV-100"
    assert invoice["status"] == "extracted"
    assert invoice["items"][0]["description"] == "Paper"
    assert len(client.get("/api/v1/invoices", headers=owner).json()) == 1
    assert client.get(f"/api/v1/invoices/{invoice['id']}", headers=other).status_code == 404
    assert list(tmp_path.rglob("*.pdf"))


def test_upload_rejects_non_pdf(client) -> None:
    client.app.dependency_overrides[get_invoice_extractor] = lambda: FakeInvoiceExtractor
    headers = register_and_get_headers(client, "invoice-invalid@example.com")
    response = client.post(
        "/api/v1/invoices/upload",
        headers=headers,
        files={"file": ("bill.txt", b"not a pdf", "text/plain")},
    )
    assert response.status_code == 415


def test_upload_is_saved_for_manual_review_when_groq_key_is_missing(
    client, tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "invoice_upload_dir", str(tmp_path))
    monkeypatch.setattr(settings, "groq_api_key", None)
    headers = register_and_get_headers(client, "invoice-manual-review@example.com")

    response = client.post(
        "/api/v1/invoices/upload",
        headers=headers,
        files={"file": ("bill.pdf", make_pdf(), "application/pdf")},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "needs_review"
    assert "manually" in response.json()["review_notes"]

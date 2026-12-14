"""Tests for vendor and purchase order ownership and CRUD behavior."""


def register_and_get_headers(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": email.split("@")[0], "email": email, "password": "a-strong-password-123"},
    )
    assert response.status_code == 201

    token_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "a-strong-password-123"},
    )
    assert token_response.status_code == 200
    return {"Authorization": f"Bearer {token_response.json()['access_token']}"}


def create_vendor(client, headers: dict[str, str], vendor_code: str = "V-100"):
    return client.post(
        "/api/v1/vendors",
        headers=headers,
        json={"name": "Northwind Supplies", "vendor_code": vendor_code, "email": "ap@northwind.example"},
    )


def test_vendor_routes_require_sign_in(client) -> None:
    assert client.get("/api/v1/vendors").status_code == 401
    assert client.get("/api/v1/purchase-orders").status_code == 401


def test_vendor_crud_and_owner_isolation(client) -> None:
    owner_headers = register_and_get_headers(client, "owner@example.com")
    other_headers = register_and_get_headers(client, "other@example.com")

    created = create_vendor(client, owner_headers)
    assert created.status_code == 201
    vendor_id = created.json()["id"]
    assert "owner_user_id" not in created.json()

    assert create_vendor(client, owner_headers).status_code == 409
    assert create_vendor(client, other_headers).status_code == 201

    assert client.get(f"/api/v1/vendors/{vendor_id}", headers=owner_headers).status_code == 200
    assert client.get(f"/api/v1/vendors/{vendor_id}", headers=other_headers).status_code == 404
    assert len(client.get("/api/v1/vendors", headers=owner_headers).json()) == 1

    updated = client.patch(
        f"/api/v1/vendors/{vendor_id}",
        headers=owner_headers,
        json={"name": "Northwind Office Supplies"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Northwind Office Supplies"

    assert client.delete(f"/api/v1/vendors/{vendor_id}", headers=owner_headers).status_code == 204
    assert client.get(f"/api/v1/vendors/{vendor_id}", headers=owner_headers).status_code == 404


def test_purchase_order_crud_and_vendor_ownership(client) -> None:
    owner_headers = register_and_get_headers(client, "orders@example.com")
    other_headers = register_and_get_headers(client, "supplier@example.com")
    vendor = create_vendor(client, owner_headers).json()
    other_vendor = create_vendor(client, other_headers, "V-200").json()

    foreign_vendor_order = client.post(
        "/api/v1/purchase-orders",
        headers=owner_headers,
        json={"po_number": "PO-foreign", "vendor_id": other_vendor["id"], "order_date": "2026-12-01"},
    )
    assert foreign_vendor_order.status_code == 404

    created = client.post(
        "/api/v1/purchase-orders",
        headers=owner_headers,
        json={"po_number": "PO-100", "vendor_id": vendor["id"], "order_date": "2026-12-01"},
    )
    assert created.status_code == 201
    order_id = created.json()["id"]
    assert created.json()["status"] == "open"

    assert client.get(f"/api/v1/purchase-orders/{order_id}", headers=other_headers).status_code == 404
    assert len(client.get("/api/v1/purchase-orders", headers=owner_headers).json()) == 1

    updated = client.patch(
        f"/api/v1/purchase-orders/{order_id}",
        headers=owner_headers,
        json={"status": "partially_received"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "partially_received"

    assert client.delete(f"/api/v1/vendors/{vendor['id']}", headers=owner_headers).status_code == 409
    assert client.delete(f"/api/v1/purchase-orders/{order_id}", headers=owner_headers).status_code == 204
    assert client.delete(f"/api/v1/vendors/{vendor['id']}", headers=owner_headers).status_code == 204

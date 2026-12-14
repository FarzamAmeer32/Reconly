"""Tests for registration, login, and bearer-token access."""

from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import settings


def register(client, email: str = "sam@example.com"):
    return client.post(
        "/api/v1/auth/register",
        json={"name": "Sam User", "email": email, "password": "a-strong-password-123"},
    )


def login(client, email: str = "sam@example.com"):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "a-strong-password-123"},
    )


def test_register_login_and_read_current_user(client) -> None:
    response = register(client)

    assert response.status_code == 201
    assert response.json()["email"] == "sam@example.com"
    assert "password" not in response.json()
    assert "hashed_password" not in response.json()

    token_response = login(client)
    assert token_response.status_code == 200
    assert token_response.json()["token_type"] == "bearer"

    current = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token_response.json()['access_token']}"},
    )
    assert current.status_code == 200
    assert current.json()["name"] == "Sam User"


def test_registration_rejects_duplicate_email(client) -> None:
    assert register(client).status_code == 201
    assert register(client).status_code == 409


def test_login_rejects_wrong_password(client) -> None:
    register(client)
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "sam@example.com", "password": "the-wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Email or password is incorrect."


def test_missing_invalid_and_expired_tokens_are_rejected(client) -> None:
    register(client)

    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-token"},
    ).status_code == 401

    now = datetime.now(UTC)
    expired_token = jwt.encode(
        {"sub": "1", "iat": now - timedelta(minutes=2), "exp": now - timedelta(minutes=1)},
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    assert client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    ).status_code == 401

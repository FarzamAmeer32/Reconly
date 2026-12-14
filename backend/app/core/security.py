"""Password hashing and signed login-token helpers."""

from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Turn a password into a one-way hash for database storage."""

    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a supplied password against its stored hash."""

    return password_hasher.verify(password, password_hash)


def create_access_token(user_id: int) -> str:
    """Create a signed token that expires after the configured time."""

    now = datetime.now(UTC)
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "iat": now, "exp": expires}
    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def get_user_id_from_token(token: str) -> int | None:
    """Return the token's user ID, or None if the token is invalid or expired."""

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError:
        return None

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdecimal():
        return None
    return int(subject)

"""Authentication endpoint handlers."""

import jwt
import hashlib
from datetime import datetime, timezone, timedelta
from config.settings import settings


# Simulated user store (in production, this would be a database)
USER_STORE = {
    "admin@company.com": {
        "id": "usr_001",
        "name": "Admin User",
        "email": "admin@company.com",
        "password_hash": hashlib.sha256(b"admin123").hexdigest(),
        "role": "admin",
    },
    "user@company.com": {
        "id": "usr_002",
        "name": "Regular User",
        "email": "user@company.com",
        "password_hash": hashlib.sha256(b"user123").hexdigest(),
        "role": "user",
    },
}


def login(email: str, password: str) -> dict:
    """Authenticate user and return JWT token.

    Args:
        email: User's email address.
        password: User's password (plaintext — hashed before comparison).

    Returns:
        Dict with access_token and token_type.

    Raises:
        ValueError: If credentials are invalid.
    """
    user = USER_STORE.get(email)
    if not user:
        raise ValueError("Invalid credentials")

    password_hash = hashlib.sha256(password.encode()).hexdigest()
    if password_hash != user["password_hash"]:
        raise ValueError("Invalid credentials")

    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user["role"],
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(
            minutes=settings.JWT_EXPIRY_MINUTES
        ),
    }

    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.JWT_EXPIRY_MINUTES * 60,
    }


def logout(token: str) -> dict:
    """Invalidate a token (placeholder — no token blocklist implemented).

    WARNING: This does not actually invalidate the token.
    Tokens remain valid until they expire.
    """
    # TODO: Implement token blocklist with Redis
    return {"message": "Logged out successfully"}


def refresh_token(token: str) -> dict:
    """Issue a new token from an existing valid token."""
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
    except jwt.InvalidTokenError:
        raise ValueError("Invalid token for refresh")

    new_payload = {
        "sub": payload["sub"],
        "email": payload["email"],
        "role": payload["role"],
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(
            minutes=settings.JWT_EXPIRY_MINUTES
        ),
    }

    new_token = jwt.encode(
        new_payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM
    )
    return {"access_token": new_token, "token_type": "bearer"}

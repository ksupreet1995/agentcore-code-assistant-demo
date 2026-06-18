"""Authentication and authorization middleware."""

import jwt
import functools
from datetime import datetime, timezone
from config.settings import settings


class AuthenticationError(Exception):
    """Raised when authentication fails."""
    pass


class AuthorizationError(Exception):
    """Raised when user lacks required permissions."""
    pass


def decode_jwt_token(token: str) -> dict:
    """Decode and validate a JWT token.

    Args:
        token: The JWT token string.

    Returns:
        Decoded token payload.

    Raises:
        AuthenticationError: If token is invalid or expired.
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise AuthenticationError("Token has expired")
    except jwt.InvalidTokenError:
        raise AuthenticationError("Invalid token")


def require_auth(func):
    """Decorator that requires a valid JWT token.

    Extracts the token from the Authorization header,
    validates it, and injects the user context.
    """
    @functools.wraps(func)
    def wrapper(request, *args, **kwargs):
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            raise AuthenticationError("Missing or invalid Authorization header")

        token = auth_header.split(" ")[1]
        user_context = decode_jwt_token(token)

        # BUG: Does not check token expiry timestamp against current time
        # The jwt.decode should handle this, but we're not passing
        # options={"verify_exp": True} explicitly

        request.user = user_context
        return func(request, *args, **kwargs)

    return wrapper

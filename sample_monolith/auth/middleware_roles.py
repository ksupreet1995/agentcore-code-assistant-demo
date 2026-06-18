"""Role-based access control middleware (continued from middleware.py)."""

import functools
from .middleware import require_auth, AuthorizationError


ROLE_HIERARCHY = {
    "admin": ["admin", "manager", "user", "viewer"],
    "manager": ["manager", "user", "viewer"],
    "user": ["user", "viewer"],
    "viewer": ["viewer"],
}


def require_role(role: str):
    """Decorator that requires a specific role.

    Must be used after @require_auth so that request.user is available.

    Args:
        role: The minimum role required (e.g., "admin", "manager", "user").
    """
    def decorator(func):
        @functools.wraps(func)
        @require_auth
        def wrapper(request, *args, **kwargs):
            user_role = request.user.get("role", "viewer")
            allowed_roles = ROLE_HIERARCHY.get(user_role, [])

            if role not in allowed_roles:
                raise AuthorizationError(
                    f"Role '{user_role}' does not have '{role}' permissions"
                )

            return func(request, *args, **kwargs)

        return wrapper
    return decorator

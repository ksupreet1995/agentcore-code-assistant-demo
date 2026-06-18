"""User REST API endpoints."""

from auth.middleware import require_auth
from auth.middleware_roles import require_role
from . import service
from .models import CreateUserRequest, UpdateUserRequest


class router:
    """User routes (simulates a Flask/FastAPI router)."""

    @staticmethod
    @require_role("admin")
    def list_users(request):
        """GET /api/users — List all users (admin only)."""
        status = request.query_params.get("status")
        role = request.query_params.get("role")
        users = service.list_users(status=status, role=role)
        return {"users": users, "total": len(users)}

    @staticmethod
    @require_auth
    def get_user(request, user_id: str):
        """GET /api/users/{id} — Get user details."""
        user = service.get_user(user_id)
        if not user:
            return {"error": "User not found"}, 404
        return user

    @staticmethod
    @require_role("admin")
    def create_user(request):
        """POST /api/users — Create a new user (admin only)."""
        body = request.json
        req = CreateUserRequest(
            name=body["name"],
            email=body["email"],
            role=body["role"],
            password=body["password"],
        )
        user = service.create_user(req)
        return user, 201

    @staticmethod
    @require_role("admin")
    def update_user(request, user_id: str):
        """PUT /api/users/{id} — Update a user (admin only)."""
        body = request.json
        req = UpdateUserRequest(
            name=body.get("name"),
            email=body.get("email"),
            role=body.get("role"),
            status=body.get("status"),
        )
        user = service.update_user(user_id, req)
        if not user:
            return {"error": "User not found"}, 404
        return user

    @staticmethod
    @require_role("admin")
    def delete_user(request, user_id: str):
        """DELETE /api/users/{id} — Soft-delete a user (admin only)."""
        success = service.delete_user(user_id)
        if not success:
            return {"error": "User not found"}, 404
        return {"message": "User deactivated"}

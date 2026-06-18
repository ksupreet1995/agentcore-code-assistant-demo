"""User business logic / service layer."""

from typing import Optional
from .models import User, CreateUserRequest, UpdateUserRequest
import hashlib
import uuid


# In-memory user store (simulates database)
_users_db: dict[str, User] = {
    "usr_001": User(id="usr_001", name="Admin User", email="admin@company.com", role="admin"),
    "usr_002": User(id="usr_002", name="Regular User", email="user@company.com", role="user"),
    "usr_003": User(id="usr_003", name="Jane Manager", email="jane@company.com", role="manager"),
    "usr_004": User(id="usr_004", name="Bob Viewer", email="bob@company.com", role="viewer", status="inactive"),
}


def list_users(status: Optional[str] = None, role: Optional[str] = None) -> list[dict]:
    """List users with optional filtering."""
    users = list(_users_db.values())

    if status:
        users = [u for u in users if u.status == status]
    if role:
        users = [u for u in users if u.role == role]

    return [u.to_dict() for u in users]


def get_user(user_id: str) -> Optional[dict]:
    """Get a single user by ID."""
    user = _users_db.get(user_id)
    return user.to_dict() if user else None


def create_user(request: CreateUserRequest) -> dict:
    """Create a new user."""
    user_id = f"usr_{uuid.uuid4().hex[:8]}"
    user = User(
        id=user_id,
        name=request.name,
        email=request.email,
        role=request.role,
    )
    _users_db[user_id] = user
    return user.to_dict()


def update_user(user_id: str, request: UpdateUserRequest) -> Optional[dict]:
    """Update an existing user."""
    user = _users_db.get(user_id)
    if not user:
        return None

    if request.name:
        user.name = request.name
    if request.email:
        user.email = request.email
    if request.role:
        user.role = request.role
    if request.status:
        user.status = request.status

    return user.to_dict()


def delete_user(user_id: str) -> bool:
    """Soft-delete a user (sets status to inactive)."""
    user = _users_db.get(user_id)
    if not user:
        return False
    user.status = "inactive"
    return True

"""User data models."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class User:
    """Represents a user in the system."""

    id: str
    name: str
    email: str
    role: str  # admin, manager, user, viewer
    status: str = "active"  # active, inactive, suspended
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_login: Optional[datetime] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "last_login": self.last_login.isoformat() if self.last_login else None,
        }


@dataclass
class CreateUserRequest:
    """Request payload for creating a new user."""

    name: str
    email: str
    role: str
    password: str


@dataclass
class UpdateUserRequest:
    """Request payload for updating user details."""

    name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    status: Optional[str] = None

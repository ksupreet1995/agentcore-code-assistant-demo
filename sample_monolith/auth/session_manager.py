"""Session management for authenticated users."""

from datetime import datetime, timezone, timedelta
from config.settings import settings


# In-memory session store (production would use Redis)
_sessions: dict = {}


class Session:
    """Represents an active user session."""

    def __init__(self, user_id: str, token: str):
        self.user_id = user_id
        self.token = token
        self.created_at = datetime.now(timezone.utc)
        self.last_active = datetime.now(timezone.utc)
        self.metadata: dict = {}

    @property
    def is_expired(self) -> bool:
        elapsed = (datetime.now(timezone.utc) - self.last_active).total_seconds()
        return elapsed > settings.SESSION_TIMEOUT_SECONDS

    def touch(self):
        """Update last activity timestamp."""
        self.last_active = datetime.now(timezone.utc)


def create_session(user_id: str, token: str) -> Session:
    """Create a new session for a user."""
    session = Session(user_id=user_id, token=token)
    _sessions[token] = session
    return session


def get_session(token: str) -> Session | None:
    """Retrieve a session by token. Returns None if expired or missing."""
    session = _sessions.get(token)
    if session is None:
        return None
    if session.is_expired:
        destroy_session(token)
        return None
    session.touch()
    return session


def destroy_session(token: str) -> bool:
    """Remove a session."""
    if token in _sessions:
        del _sessions[token]
        return True
    return False


def get_active_sessions_count() -> int:
    """Return count of active (non-expired) sessions."""
    now = datetime.now(timezone.utc)
    active = [
        s for s in _sessions.values()
        if (now - s.last_active).total_seconds() <= settings.SESSION_TIMEOUT_SECONDS
    ]
    return len(active)

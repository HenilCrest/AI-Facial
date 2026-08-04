"""User repository (single responsibility, per DATABASE.md's users table).

The only place raw SQLAlchemy queries against `users` are written
(CODING_STANDARDS.md §6) — the service layer never touches the session
directly.
"""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.user import User


class UserRepository:
    """Data access for the `users` table (`DATABASE.md` §5.1)."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Return the user row with `user_id`, or `None` if it doesn't exist."""
        return self._db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Return the user row with `email`, or `None` if it doesn't exist."""
        return self._db.execute(select(User).where(User.email == email)).scalar_one_or_none()

    def create(self, email: str, password_hash: str) -> User:
        """Create and flush a new account row (TASK-5.4 signup)."""
        user = User(email=email, password_hash=password_hash)
        self._db.add(user)
        self._db.flush()
        return user

    def update_last_seen(self, user: User, timestamp: datetime) -> None:
        """Persist `timestamp` as `user.last_seen_at`."""
        user.last_seen_at = timestamp
        self._db.add(user)

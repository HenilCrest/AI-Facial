"""User repository (single responsibility, per DATABASE.md's users table).

The only place raw SQLAlchemy queries against `users` are written
(CODING_STANDARDS.md §6) — the service layer never touches the session
directly.
"""

import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.db.models.user import User


class UserRepository:
    """Data access for the `users` table (`DATABASE.md` §5.1)."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Return the user row with `user_id`, or `None` if it doesn't exist."""
        return self._db.get(User, user_id)

    def create(self) -> User:
        """Create and flush a new, identity-only user row (guest bootstrap).

        No `email` is set — this is the minimal anonymous identity anchor
        `DATABASE.md` §5.1 designs for; email capture is not part of Phase 1.
        """
        user = User()
        self._db.add(user)
        self._db.flush()
        return user

    def update_last_seen(self, user: User, timestamp: datetime) -> None:
        """Persist `timestamp` as `user.last_seen_at` (TASK-5.2)."""
        user.last_seen_at = timestamp
        self._db.add(user)

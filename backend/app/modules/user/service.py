"""User session bootstrap (create-or-fetch a users row) and activity tracking.

TASK-5.1: create-or-fetch a `users` row for the anonymous session identity.
TASK-5.2: debounced `last_seen_at` update logic.
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.db.models.user import User
from app.modules.user.repository import UserRepository

# How often `last_seen_at` is allowed to be written per user (TASK-5.2:
# "without adding write overhead to every single call"). Five minutes is a
# conservative default — no source document specifies a value — chosen
# because it's frequent enough for the dashboard/analytics use this column
# exists for, while keeping a write off the hot path of most requests.
LAST_SEEN_DEBOUNCE = timedelta(minutes=5)


class UserService:
    """Business logic for the minimal identity/session anchor."""

    def __init__(self, repository: UserRepository) -> None:
        self._repository = repository

    def bootstrap_user(self) -> User:
        """Create a brand-new anonymous user row (first-visit bootstrap)."""
        return self._repository.create()

    def get_existing_user(self, user_id: uuid.UUID) -> User | None:
        """Resolve a returning session's `user_id` to its row, if it still exists."""
        return self._repository.get_by_id(user_id)

    def touch_last_seen(self, user: User) -> None:
        """Update `user.last_seen_at` if the debounce window has elapsed.

        A no-op (no write) when the user was already recorded as seen within
        `LAST_SEEN_DEBOUNCE` of now, so an active session doesn't cost a
        write on every single authenticated request.
        """
        now = datetime.now(UTC)
        if user.last_seen_at is None or now - user.last_seen_at >= LAST_SEEN_DEBOUNCE:
            self._repository.update_last_seen(user, now)

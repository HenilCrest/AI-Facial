"""User/Auth business logic: signup, signin, and activity tracking (TASK-5.4).

Account creation, credential verification, and session issuance are
handled here; `auth/router.py` (TASK-5.5) wires this to HTTP and owns
cookie issuance (the session-token mechanism itself, `core/security.py`,
predates and is reused unchanged by this module).
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import hash_password, verify_password
from app.db.models.user import User
from app.modules.user.repository import UserRepository

# How often `last_seen_at` is allowed to be written per user, so an active
# session doesn't cost a write on every single authenticated request. Five
# minutes is a conservative default — no source document specifies a value.
LAST_SEEN_DEBOUNCE = timedelta(minutes=5)

_DUPLICATE_EMAIL_MESSAGE = "This email is already registered."
_INVALID_CREDENTIALS_MESSAGE = "The email or password is incorrect."


class UserService:
    """Business logic for account creation, credential verification, and session anchoring."""

    def __init__(self, repository: UserRepository) -> None:
        self._repository = repository

    def sign_up(self, email: str, password: str) -> User:
        """Create a new account (`API_SPEC.md` §8.0.1).

        Raises:
            ConflictError: `email` is already registered
                (`EMAIL_ALREADY_REGISTERED`). No partial account is left
                behind — the row is never created in this path.
        """
        if self._repository.get_by_email(email) is not None:
            raise ConflictError(
                _DUPLICATE_EMAIL_MESSAGE,
                errors=[{"field": "email", "code": "EMAIL_ALREADY_REGISTERED"}],
            )
        return self._repository.create(email=email, password_hash=hash_password(password))

    def sign_in(self, email: str, password: str) -> User:
        """Verify credentials and return the matching account (`API_SPEC.md` §8.0.2).

        Raises:
            UnauthorizedError: `email` not found, or `password` incorrect.
                Identical in both cases (message and `errors[].code`) so
                this endpoint never leaks whether a given email is
                registered — account-enumeration prevention.
        """
        user = self._repository.get_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            raise UnauthorizedError(
                _INVALID_CREDENTIALS_MESSAGE,
                errors=[{"field": "password", "code": "INVALID_CREDENTIALS"}],
            )
        return user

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

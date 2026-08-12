"""Unit tests for `UserService` (TASK-5.4 signup/signin, last-seen debounce).

The repository is faked (not the real DB) per CODING_STANDARDS.md §15
("Service tests: business-rule enforcement... with repositories mocked") —
these tests are about the service's business rules, not persistence.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import hash_password
from app.db.models.user import User
from app.modules.user.service import UserService


class _FakeUserRepository:
    """Minimal stand-in for `UserRepository`, tracking call counts."""

    def __init__(self, users: list[User] | None = None) -> None:
        self._users_by_email: dict[str, User] = {u.email: u for u in (users or [])}
        self.update_last_seen_calls = 0
        self.create_calls = 0

    def get_by_email(self, email: str) -> User | None:
        return self._users_by_email.get(email)

    def get_by_id(self, user_id: uuid.UUID) -> User | None:  # pragma: no cover - unused here
        raise NotImplementedError

    def create(self, email: str, password_hash: str) -> User:
        self.create_calls += 1
        user = User(id=uuid.uuid4(), email=email, password_hash=password_hash)
        self._users_by_email[email] = user
        return user

    def update_last_seen(self, user: User, timestamp: datetime) -> None:
        self.update_last_seen_calls += 1
        user.last_seen_at = timestamp


def test_sign_up_creates_a_new_account_with_a_hashed_password() -> None:
    repo = _FakeUserRepository()
    service = UserService(repo)  # type: ignore[arg-type]

    user = service.sign_up("jane@example.com", "correct-horse-battery-staple")

    assert user.email == "jane@example.com"
    assert user.password_hash != "correct-horse-battery-staple"
    assert repo.create_calls == 1


def test_sign_up_rejects_a_duplicate_email_without_creating_a_partial_account() -> None:
    existing = User(id=uuid.uuid4(), email="jane@example.com", password_hash="x")
    repo = _FakeUserRepository(users=[existing])
    service = UserService(repo)  # type: ignore[arg-type]

    with pytest.raises(ConflictError) as exc_info:
        service.sign_up("jane@example.com", "another-password")

    assert exc_info.value.errors == [{"field": "email", "code": "EMAIL_ALREADY_REGISTERED"}]
    assert repo.create_calls == 0


def test_sign_in_returns_the_user_for_correct_credentials() -> None:
    existing = User(
        id=uuid.uuid4(), email="jane@example.com", password_hash=hash_password("correct-password")
    )
    repo = _FakeUserRepository(users=[existing])
    service = UserService(repo)  # type: ignore[arg-type]

    user = service.sign_in("jane@example.com", "correct-password")

    assert user.id == existing.id


def test_sign_in_rejects_an_unknown_email() -> None:
    repo = _FakeUserRepository()
    service = UserService(repo)  # type: ignore[arg-type]

    with pytest.raises(UnauthorizedError) as exc_info:
        service.sign_in("nobody@example.com", "whatever")

    assert exc_info.value.errors == [{"field": "password", "code": "INVALID_CREDENTIALS"}]


def test_sign_in_rejects_an_incorrect_password_identically_to_unknown_email() -> None:
    existing = User(
        id=uuid.uuid4(), email="jane@example.com", password_hash=hash_password("correct-password")
    )
    repo = _FakeUserRepository(users=[existing])
    service = UserService(repo)  # type: ignore[arg-type]

    with pytest.raises(UnauthorizedError) as exc_info:
        service.sign_in("jane@example.com", "wrong-password")

    # Identical shape to the unknown-email case — account-enumeration prevention.
    assert exc_info.value.message == "The email or password is incorrect."
    assert exc_info.value.errors == [{"field": "password", "code": "INVALID_CREDENTIALS"}]


def test_touch_last_seen_writes_when_never_seen_before() -> None:
    repo = _FakeUserRepository()
    service = UserService(repo)  # type: ignore[arg-type]
    user = User(id=uuid.uuid4(), email="jane@example.com", password_hash="x")
    assert user.last_seen_at is None

    service.touch_last_seen(user)

    assert repo.update_last_seen_calls == 1
    assert user.last_seen_at is not None


def test_touch_last_seen_is_debounced_within_the_window() -> None:
    repo = _FakeUserRepository()
    service = UserService(repo)  # type: ignore[arg-type]
    user = User(
        id=uuid.uuid4(), email="jane@example.com", password_hash="x", last_seen_at=datetime.now(UTC)
    )

    service.touch_last_seen(user)

    assert repo.update_last_seen_calls == 0


def test_touch_last_seen_writes_again_once_the_window_elapses() -> None:
    repo = _FakeUserRepository()
    service = UserService(repo)  # type: ignore[arg-type]
    user = User(
        id=uuid.uuid4(),
        email="jane@example.com",
        password_hash="x",
        last_seen_at=datetime.now(UTC) - timedelta(minutes=10),
    )

    service.touch_last_seen(user)

    assert repo.update_last_seen_calls == 1

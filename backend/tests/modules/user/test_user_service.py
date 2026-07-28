"""Unit tests for `UserService` (TASK-5.1 bootstrap, TASK-5.2 debounce).

The repository is faked (not the real DB) per CODING_STANDARDS.md §15
("Service tests: business-rule enforcement... with repositories mocked") —
these tests are about the debounce rule itself, not persistence.
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.db.models.user import User
from app.modules.user.service import UserService


class _FakeUserRepository:
    """Minimal stand-in for `UserRepository`, tracking call counts."""

    def __init__(self) -> None:
        self.update_last_seen_calls = 0

    def create(self) -> User:
        return User(id=uuid.uuid4())

    def get_by_id(self, user_id: uuid.UUID) -> User | None:  # pragma: no cover - unused here
        raise NotImplementedError

    def update_last_seen(self, user: User, timestamp: datetime) -> None:
        self.update_last_seen_calls += 1
        user.last_seen_at = timestamp


def test_bootstrap_user_delegates_to_the_repository() -> None:
    repo = _FakeUserRepository()
    service = UserService(repo)

    user = service.bootstrap_user()

    assert user.id is not None


def test_touch_last_seen_writes_when_never_seen_before() -> None:
    repo = _FakeUserRepository()
    service = UserService(repo)
    user = User(id=uuid.uuid4())
    assert user.last_seen_at is None

    service.touch_last_seen(user)

    assert repo.update_last_seen_calls == 1
    assert user.last_seen_at is not None


def test_touch_last_seen_is_debounced_within_the_window() -> None:
    repo = _FakeUserRepository()
    service = UserService(repo)
    user = User(id=uuid.uuid4(), last_seen_at=datetime.now(UTC))

    service.touch_last_seen(user)

    assert repo.update_last_seen_calls == 0


def test_touch_last_seen_writes_again_once_the_window_elapses() -> None:
    repo = _FakeUserRepository()
    service = UserService(repo)
    user = User(id=uuid.uuid4(), last_seen_at=datetime.now(UTC) - timedelta(minutes=10))

    service.touch_last_seen(user)

    assert repo.update_last_seen_calls == 1

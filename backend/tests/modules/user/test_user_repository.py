"""Tests for `UserRepository` (TASK-5.4)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.modules.user.repository import UserRepository


def test_create_persists_a_new_account(db_session: Session) -> None:
    repo = UserRepository(db_session)

    user = repo.create(email="jane@example.com", password_hash="hashed-value")

    assert user.id is not None
    assert user.email == "jane@example.com"
    assert user.password_hash == "hashed-value"


def test_get_by_id_returns_the_matching_user(db_session: Session) -> None:
    repo = UserRepository(db_session)
    created = repo.create(email="jane@example.com", password_hash="hashed-value")

    found = repo.get_by_id(created.id)

    assert found is not None
    assert found.id == created.id


def test_get_by_id_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = UserRepository(db_session)

    assert repo.get_by_id(uuid.uuid4()) is None


def test_get_by_email_returns_the_matching_user(db_session: Session) -> None:
    repo = UserRepository(db_session)
    created = repo.create(email="jane@example.com", password_hash="hashed-value")

    found = repo.get_by_email("jane@example.com")

    assert found is not None
    assert found.id == created.id


def test_get_by_email_returns_none_for_an_unknown_email(db_session: Session) -> None:
    repo = UserRepository(db_session)

    assert repo.get_by_email("nobody@example.com") is None


def test_update_last_seen_persists_the_timestamp(db_session: Session) -> None:
    repo = UserRepository(db_session)
    user = repo.create(email="jane@example.com", password_hash="hashed-value")
    timestamp = datetime.now(UTC)

    repo.update_last_seen(user, timestamp)
    db_session.flush()

    refetched = repo.get_by_id(user.id)
    assert refetched is not None
    assert refetched.last_seen_at == timestamp

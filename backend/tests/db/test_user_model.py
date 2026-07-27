"""Constraint tests for the users table (TASK-2.3, DATABASE.md §5.1)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.user import User


def test_id_and_created_at_are_server_generated(db_session: Session) -> None:
    user = User()
    db_session.add(user)
    db_session.flush()

    assert user.id is not None
    assert user.created_at is not None
    assert user.email is None
    assert user.last_seen_at is None


def test_duplicate_email_rejected(db_session: Session) -> None:
    db_session.add(User(email="dup@example.com"))
    db_session.flush()

    db_session.add(User(email="dup@example.com"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_duplicate_null_emails_allowed(db_session: Session) -> None:
    db_session.add(User(email=None))
    db_session.add(User(email=None))
    db_session.flush()  # must not raise — nullable-unique allows many nulls

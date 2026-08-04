"""Constraint tests for the users table (TASK-5.2, DATABASE.md §5.1).

Supersedes the prior anonymous-session-anchor version of this file:
`email`/`password_hash` are now required and `email` is unique.
"""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.user import User


def test_id_and_created_at_are_server_generated(db_session: Session) -> None:
    user = User(email="jane@example.com", password_hash="hashed-value")
    db_session.add(user)
    db_session.flush()

    assert user.id is not None
    assert user.created_at is not None
    assert user.email == "jane@example.com"
    assert user.password_hash == "hashed-value"
    assert user.last_seen_at is None


def test_duplicate_email_rejected(db_session: Session) -> None:
    db_session.add(User(email="dup@example.com", password_hash="hashed-value"))
    db_session.flush()

    db_session.add(User(email="dup@example.com", password_hash="hashed-value"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_email_is_required_at_the_database_level(db_session: Session) -> None:
    # Raw SQL, bypassing the ORM/Python-side placeholder default on `User`
    # (`app/db/models/user.py`) — that default fires for both an omitted
    # *and* an explicitly-`None` ORM attribute, so it can't be used to
    # observe the underlying NOT NULL constraint. This proves the
    # constraint exists at the schema level, independent of the ORM.
    with pytest.raises(IntegrityError):
        db_session.execute(
            text("INSERT INTO users (email, password_hash) VALUES (NULL, 'x')")
        )
        db_session.flush()


def test_password_hash_is_required_at_the_database_level(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        db_session.execute(
            text("INSERT INTO users (email, password_hash) VALUES ('jane@example.com', NULL)")
        )
        db_session.flush()


def test_bare_construction_still_flushes_via_placeholder_defaults(db_session: Session) -> None:
    """`User()` (no args) is still constructible — a deliberate ORM-side
    convenience so pre-existing fixtures elsewhere in the suite that only
    need a `User` row to anchor a foreign key don't all need updating for
    this breaking schema change (`app/db/models/user.py` module docstring).
    The real signup path (TASK-5.4) always passes explicit values, so this
    default is never reachable outside test scaffolding.
    """
    user = User()
    db_session.add(user)
    db_session.flush()

    assert user.email is not None
    assert user.password_hash == "!unusable"

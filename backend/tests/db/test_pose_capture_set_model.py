"""Constraint tests for pose_capture_sets (P2-DB-001, PHASE2_DATABASE.md §2.2)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.user import User


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


def test_valid_capture_set_persists_with_default_status(db_session: Session) -> None:
    user = _make_user(db_session)
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()

    assert capture_set.status == "in_progress"
    assert capture_set.frozen_at is None


def test_invalid_status_rejected(db_session: Session) -> None:
    user = _make_user(db_session)
    db_session.add(PoseCaptureSet(user_id=user.id, status="not_a_real_status"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_frozen_without_frozen_at_rejected(db_session: Session) -> None:
    user = _make_user(db_session)
    db_session.add(PoseCaptureSet(user_id=user.id, status="frozen"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_frozen_with_frozen_at_persists(db_session: Session) -> None:
    from datetime import UTC, datetime

    user = _make_user(db_session)
    capture_set = PoseCaptureSet(user_id=user.id, status="frozen", frozen_at=datetime.now(UTC))
    db_session.add(capture_set)
    db_session.flush()

    assert capture_set.status == "frozen"
    assert capture_set.frozen_at is not None

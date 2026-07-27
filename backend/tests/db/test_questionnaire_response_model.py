"""Constraint tests for questionnaire_responses (TASK-2.4, DATABASE.md §5.2)."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


def test_valid_response_persists(db_session: Session) -> None:
    user = _make_user(db_session)
    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    db_session.add(response)
    db_session.flush()

    assert response.id is not None
    assert response.created_at is not None
    assert response.completed_at is None


def test_empty_object_rejected(db_session: Session) -> None:
    user = _make_user(db_session)
    db_session.add(QuestionnaireResponse(user_id=user.id, responses={}))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_null_responses_rejected(db_session: Session) -> None:
    user = _make_user(db_session)
    db_session.add(QuestionnaireResponse(user_id=user.id, responses=None))  # type: ignore[arg-type]
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_orphan_user_id_rejected(db_session: Session) -> None:
    db_session.add(QuestionnaireResponse(user_id=uuid.uuid4(), responses={"skin_type": "oily"}))
    with pytest.raises(IntegrityError):
        db_session.flush()

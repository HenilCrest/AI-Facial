"""Tests for `QuestionnaireRepository` (TASK-6.4)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.db.models.user import User
from app.modules.questionnaire.repository import QuestionnaireRepository


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


def test_create_persists_a_new_response_row(db_session: Session) -> None:
    user = _make_user(db_session)
    repo = QuestionnaireRepository(db_session)

    response = repo.create(user.id, {"q_skin_concerns": "Aging"}, None)

    assert response.id is not None
    assert response.user_id == user.id
    assert response.completed_at is None


def test_create_sets_completed_at_when_given(db_session: Session) -> None:
    user = _make_user(db_session)
    repo = QuestionnaireRepository(db_session)
    timestamp = datetime.now(UTC)

    response = repo.create(user.id, {"q_skin_concerns": "Aging"}, timestamp)

    assert response.completed_at == timestamp


def test_repeated_create_calls_produce_distinct_rows(db_session: Session) -> None:
    user = _make_user(db_session)
    repo = QuestionnaireRepository(db_session)

    first = repo.create(user.id, {"q_skin_concerns": "Aging"}, None)
    second = repo.create(user.id, {"q_skin_concerns": "Other"}, None)

    assert first.id != second.id


def test_get_by_id_returns_the_matching_response(db_session: Session) -> None:
    user = _make_user(db_session)
    repo = QuestionnaireRepository(db_session)
    created = repo.create(user.id, {"q_skin_concerns": "Aging"}, None)

    found = repo.get_by_id(created.id)

    assert found is not None
    assert found.id == created.id


def test_get_by_id_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = QuestionnaireRepository(db_session)

    assert repo.get_by_id(uuid.uuid4()) is None

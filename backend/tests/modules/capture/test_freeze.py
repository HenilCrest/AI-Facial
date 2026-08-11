"""Tests for the capture-set freeze transaction (P2-DB-004)."""

import uuid

from sqlalchemy.orm import Session

from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.capture.freeze import freeze_capture_set_and_create_analysis


def _make_dependencies(db_session: Session) -> tuple[User, QuestionnaireResponse, PoseCaptureSet]:
    user = User()
    db_session.add(user)
    db_session.flush()

    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add_all([response, capture_set])
    db_session.flush()

    return user, response, capture_set


def test_freeze_succeeds_and_creates_analysis(db_session: Session) -> None:
    user, response, capture_set = _make_dependencies(db_session)

    analysis = freeze_capture_set_and_create_analysis(
        db_session,
        pose_capture_set_id=capture_set.id,
        user_id=user.id,
        questionnaire_response_id=response.id,
        schema_version="phase2-v1",
    )

    assert analysis is not None
    assert analysis.pose_capture_set_id == capture_set.id
    assert analysis.uploaded_image_id is None

    db_session.refresh(capture_set)
    assert capture_set.status == "frozen"
    assert capture_set.frozen_at is not None


def test_freeze_on_already_frozen_set_returns_none(db_session: Session) -> None:
    user, response, capture_set = _make_dependencies(db_session)

    first = freeze_capture_set_and_create_analysis(
        db_session,
        pose_capture_set_id=capture_set.id,
        user_id=user.id,
        questionnaire_response_id=response.id,
        schema_version="phase2-v1",
    )
    assert first is not None

    second_response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "dry"})
    db_session.add(second_response)
    db_session.flush()

    second = freeze_capture_set_and_create_analysis(
        db_session,
        pose_capture_set_id=capture_set.id,
        user_id=user.id,
        questionnaire_response_id=second_response.id,
        schema_version="phase2-v1",
    )
    assert second is None


def test_freeze_on_nonexistent_capture_set_returns_none(db_session: Session) -> None:
    user = User()
    db_session.add(user)
    db_session.flush()
    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    db_session.add(response)
    db_session.flush()

    result = freeze_capture_set_and_create_analysis(
        db_session,
        pose_capture_set_id=uuid.uuid4(),
        user_id=user.id,
        questionnaire_response_id=response.id,
        schema_version="phase2-v1",
    )
    assert result is None

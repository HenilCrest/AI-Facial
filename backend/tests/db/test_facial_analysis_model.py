"""Constraint tests for facial_analyses (TASK-2.6, DATABASE.md §5.4)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User


def _make_dependencies(db_session: Session) -> tuple[User, QuestionnaireResponse, UploadedImage]:
    user = User()
    db_session.add(user)
    db_session.flush()

    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/abc123.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
    )
    db_session.add_all([response, image])
    db_session.flush()

    return user, response, image


def _valid_kwargs(
    user: User, response: QuestionnaireResponse, image: UploadedImage
) -> dict[str, object]:
    return {
        "user_id": user.id,
        "questionnaire_response_id": response.id,
        "uploaded_image_id": image.id,
        "schema_version": "v1",
    }


def test_valid_analysis_defaults(db_session: Session) -> None:
    user, response, image = _make_dependencies(db_session)
    analysis = FacialAnalysis(**_valid_kwargs(user, response, image))
    db_session.add(analysis)
    db_session.flush()

    assert analysis.status == "pending"
    assert analysis.is_unlocked is False
    assert analysis.unlocked_at is None
    assert analysis.created_at is not None
    assert analysis.updated_at is not None


def test_retry_with_same_inputs_allowed(db_session: Session) -> None:
    """No uniqueness on (questionnaire_response_id, uploaded_image_id) — retries are intentional."""
    user, response, image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, response, image)
    db_session.add(FacialAnalysis(**kwargs))
    db_session.add(FacialAnalysis(**kwargs))
    db_session.flush()  # must not raise


def test_invalid_status_rejected(db_session: Session) -> None:
    user, response, image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, response, image)
    kwargs["status"] = "bogus"
    db_session.add(FacialAnalysis(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_unlocked_without_timestamp_rejected(db_session: Session) -> None:
    user, response, image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, response, image)
    kwargs["is_unlocked"] = True
    kwargs["unlocked_at"] = None
    db_session.add(FacialAnalysis(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_unlocked_with_timestamp_allowed(db_session: Session) -> None:
    import datetime as dt

    user, response, image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, response, image)
    kwargs["is_unlocked"] = True
    kwargs["unlocked_at"] = dt.datetime.now(dt.UTC)
    db_session.add(FacialAnalysis(**kwargs))
    db_session.flush()  # must not raise


def test_empty_schema_version_rejected(db_session: Session) -> None:
    user, response, image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, response, image)
    kwargs["schema_version"] = ""
    db_session.add(FacialAnalysis(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()

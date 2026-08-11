"""Constraint tests for the Phase 2 extension of facial_analyses (P2-DB-009,
PHASE2_DATABASE.md §21.1)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User


def _make_dependencies(
    db_session: Session,
) -> tuple[User, QuestionnaireResponse, UploadedImage, PoseCaptureSet]:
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
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add_all([response, image, capture_set])
    db_session.flush()

    return user, response, image, capture_set


def test_legacy_row_with_only_uploaded_image_id_persists(db_session: Session) -> None:
    user, response, image, _ = _make_dependencies(db_session)
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="v1",
    )
    db_session.add(analysis)
    db_session.flush()

    assert analysis.uploaded_image_id == image.id
    assert analysis.pose_capture_set_id is None


def test_phase2_row_with_only_pose_capture_set_id_persists(db_session: Session) -> None:
    user, response, _, capture_set = _make_dependencies(db_session)
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="v1",
    )
    db_session.add(analysis)
    db_session.flush()

    assert analysis.pose_capture_set_id == capture_set.id
    assert analysis.uploaded_image_id is None


def test_both_populated_rejected(db_session: Session) -> None:
    user, response, image, capture_set = _make_dependencies(db_session)
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        pose_capture_set_id=capture_set.id,
        schema_version="v1",
    )
    db_session.add(analysis)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_neither_populated_rejected(db_session: Session) -> None:
    user, response, _, _ = _make_dependencies(db_session)
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        schema_version="v1",
    )
    db_session.add(analysis)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_second_analysis_for_same_capture_set_rejected(db_session: Session) -> None:
    """UNIQUE(pose_capture_set_id) — the DB-level closure of the "two Start
    Analysis requests" race (§5.2, §17)."""
    user, response, _, capture_set = _make_dependencies(db_session)
    db_session.add(
        FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=response.id,
            pose_capture_set_id=capture_set.id,
            schema_version="v1",
        )
    )
    db_session.flush()

    second_response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "dry"})
    db_session.add(second_response)
    db_session.flush()
    db_session.add(
        FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=second_response.id,
            pose_capture_set_id=capture_set.id,
            schema_version="v1",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_scoring_columns_default_null(db_session: Session) -> None:
    user, response, image, _ = _make_dependencies(db_session)
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="v1",
    )
    db_session.add(analysis)
    db_session.flush()

    assert analysis.overall_score is None
    assert analysis.overall_confidence is None
    assert analysis.overall_score_contributing_features is None
    assert analysis.scoring_version is None
    assert analysis.feature_scores is None
    assert analysis.measurement_version is None
    assert analysis.fusion_version is None

"""Constraint tests for before_after_assets (P2-DB-011, PHASE2_DATABASE.md §12.1)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.before_after_asset import BeforeAfterAsset
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User


def _make_dependencies(db_session: Session) -> tuple[User, FacialAnalysis, PoseImage]:
    user = User()
    db_session.add(user)
    db_session.flush()

    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add_all([response, capture_set])
    db_session.flush()

    pose_image = PoseImage(
        pose_capture_set_id=capture_set.id,
        pose_type="FRONT_FACE",
        capture_source="upload",
        status="VALID",
        storage_reference="pose-images/front.jpg",
    )
    db_session.add(pose_image)
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="phase2-v1",
    )
    db_session.add(analysis)
    db_session.flush()

    return user, analysis, pose_image


def _valid_kwargs(user: User, analysis: FacialAnalysis, pose_image: PoseImage) -> dict[str, object]:
    return {
        "facial_analysis_id": analysis.id,
        "user_id": user.id,
        "feature": "jaw",
        "source_pose_image_id": pose_image.id,
    }


def test_valid_asset_persists_with_default_status(db_session: Session) -> None:
    user, analysis, pose_image = _make_dependencies(db_session)
    asset = BeforeAfterAsset(**_valid_kwargs(user, analysis, pose_image))
    db_session.add(asset)
    db_session.flush()

    assert asset.status == "pending"
    assert asset.generated_storage_reference is None
    assert asset.completed_at is None


def test_invalid_feature_rejected(db_session: Session) -> None:
    user, analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, analysis, pose_image)
    kwargs["feature"] = "forehead"
    db_session.add(BeforeAfterAsset(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_status_rejected(db_session: Session) -> None:
    user, analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, analysis, pose_image)
    kwargs["status"] = "queued"
    db_session.add(BeforeAfterAsset(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_generated_without_storage_reference_rejected(db_session: Session) -> None:
    import datetime as dt

    user, analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, analysis, pose_image)
    kwargs["status"] = "generated"
    kwargs["completed_at"] = dt.datetime.now(dt.UTC)
    db_session.add(BeforeAfterAsset(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_generated_without_completed_at_rejected(db_session: Session) -> None:
    user, analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, analysis, pose_image)
    kwargs["status"] = "generated"
    kwargs["generated_storage_reference"] = "generated/jaw-1.jpg"
    db_session.add(BeforeAfterAsset(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_failed_without_completed_at_rejected(db_session: Session) -> None:
    user, analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, analysis, pose_image)
    kwargs["status"] = "failed"
    kwargs["failure_reason"] = "provider timeout"
    db_session.add(BeforeAfterAsset(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_generated_with_storage_reference_and_completed_at_persists(db_session: Session) -> None:
    import datetime as dt

    user, analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, analysis, pose_image)
    kwargs["status"] = "generated"
    kwargs["generated_storage_reference"] = "generated/jaw-1.jpg"
    kwargs["completed_at"] = dt.datetime.now(dt.UTC)
    asset = BeforeAfterAsset(**kwargs)
    db_session.add(asset)
    db_session.flush()

    assert asset.status == "generated"


def test_multiple_rows_same_feature_allowed_retry_model(db_session: Session) -> None:
    """No unique constraint on (facial_analysis_id, feature) — retries are
    expected and intentional (§12.2)."""
    user, analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(user, analysis, pose_image)
    db_session.add(BeforeAfterAsset(**kwargs))
    db_session.add(BeforeAfterAsset(**kwargs))
    db_session.flush()  # must not raise

    count = (
        db_session.query(BeforeAfterAsset)
        .filter(BeforeAfterAsset.facial_analysis_id == analysis.id)
        .count()
    )
    assert count == 2


def test_no_shared_column_with_feature_scores() -> None:
    """Structural independence from scoring (§12.4): no column here
    references feature_scores/overall_score, verified via model introspection."""
    columns = {c.name for c in BeforeAfterAsset.__table__.columns}
    assert "overall_score" not in columns
    assert "feature_scores" not in columns

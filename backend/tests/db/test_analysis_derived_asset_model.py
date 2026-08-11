"""Constraint tests for analysis_derived_assets (P2-DB-010, PHASE2_DATABASE.md §4.3)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.analysis_derived_asset import AnalysisDerivedAsset
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User


def _make_dependencies(db_session: Session) -> tuple[FacialAnalysis, PoseImage]:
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

    return analysis, pose_image


def _valid_kwargs(analysis: FacialAnalysis, pose_image: PoseImage) -> dict[str, object]:
    return {
        "facial_analysis_id": analysis.id,
        "feature": "jaw",
        "source_pose_image_id": pose_image.id,
        "asset_type": "crop",
    }


def test_valid_asset_persists_with_default_status(db_session: Session) -> None:
    analysis, pose_image = _make_dependencies(db_session)
    asset = AnalysisDerivedAsset(**_valid_kwargs(analysis, pose_image))
    db_session.add(asset)
    db_session.flush()

    assert asset.status == "pending"
    assert asset.storage_reference is None


def test_invalid_feature_rejected(db_session: Session) -> None:
    analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(analysis, pose_image)
    kwargs["feature"] = "forehead"
    db_session.add(AnalysisDerivedAsset(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_asset_type_rejected(db_session: Session) -> None:
    analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(analysis, pose_image)
    kwargs["asset_type"] = "video"
    db_session.add(AnalysisDerivedAsset(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_status_rejected(db_session: Session) -> None:
    analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(analysis, pose_image)
    kwargs["status"] = "done"
    db_session.add(AnalysisDerivedAsset(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_multiple_assets_same_feature_allowed(db_session: Session) -> None:
    """No unique constraint on (facial_analysis_id, feature) — multiple
    derived assets per feature (e.g. crop + annotation) are expected."""
    analysis, pose_image = _make_dependencies(db_session)
    kwargs = _valid_kwargs(analysis, pose_image)
    db_session.add(AnalysisDerivedAsset(**kwargs))
    db_session.add(AnalysisDerivedAsset(**{**kwargs, "asset_type": "annotation"}))
    db_session.flush()  # must not raise

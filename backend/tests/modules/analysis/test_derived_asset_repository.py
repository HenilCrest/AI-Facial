"""Tests for `AnalysisDerivedAssetRepository` (P2-DERIV-003)."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository


def _make_phase2_analysis(db_session: Session) -> tuple[FacialAnalysis, PoseImage]:
    user = User()
    db_session.add(user)
    db_session.flush()

    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add_all([response, capture_set])
    db_session.flush()

    pose_image = PoseImage(
        pose_capture_set_id=capture_set.id,
        pose_type="FRONT_FACE",
        capture_source="upload",
        status="VALID",
        storage_reference="poses/front.jpg",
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


class TestCreateGenerated:
    def test_persists_a_generated_row_with_storage_reference(self, db_session: Session) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = AnalysisDerivedAssetRepository(db_session)

        asset = repo.create_generated(analysis.id, "eyes", pose_image.id, "crop", "derived/x.png")

        assert asset.status == "generated"
        assert asset.storage_reference == "derived/x.png"
        assert asset.feature == "eyes"
        assert asset.asset_type == "crop"
        assert asset.source_pose_image_id == pose_image.id


class TestCreateFailed:
    def test_persists_a_failed_row_without_storage_reference(self, db_session: Session) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = AnalysisDerivedAssetRepository(db_session)

        asset = repo.create_failed(analysis.id, "ears", pose_image.id, "annotation")

        assert asset.status == "failed"
        assert asset.storage_reference is None


class TestListGeneratedByAnalysis:
    def test_only_generated_rows_are_returned(self, db_session: Session) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = AnalysisDerivedAssetRepository(db_session)
        repo.create_generated(analysis.id, "eyes", pose_image.id, "crop", "derived/eyes-crop.png")
        repo.create_generated(
            analysis.id, "eyes", pose_image.id, "annotation", "derived/eyes-annotation.png"
        )
        repo.create_failed(analysis.id, "jaw", pose_image.id, "crop")

        results = repo.list_generated_by_analysis(analysis.id)

        assert len(results) == 2
        assert {r.feature for r in results} == {"eyes"}
        assert all(r.status == "generated" for r in results)

    def test_empty_for_an_analysis_with_no_derived_assets(self, db_session: Session) -> None:
        analysis, _pose_image = _make_phase2_analysis(db_session)
        repo = AnalysisDerivedAssetRepository(db_session)

        assert repo.list_generated_by_analysis(analysis.id) == []

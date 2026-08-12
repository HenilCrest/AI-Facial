"""Tests for `ReportService.get_visual_evidence_derived` (P2-DERIV-004)."""

import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.capture.repository import PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report.repository import ReportFileRepository
from app.modules.report.service import ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository


def _make_phase2_analysis(
    db_session: Session, *, is_unlocked: bool = True
) -> tuple[FacialAnalysis, PoseImage]:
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
    if is_unlocked:
        analysis.is_unlocked = True
        analysis.unlocked_at = datetime.now(UTC)
    db_session.add(analysis)
    db_session.flush()
    return analysis, pose_image


def _make_service(
    db_session: Session, tmp_path: Path, *, with_derived: bool = True
) -> ReportService:
    backend = LocalFilesystemStorage(tmp_path)
    return ReportService(
        analysis_repository=FacialAnalysisRepository(db_session),
        report_file_repository=ReportFileRepository(db_session),
        storage=ReportStorage(backend),
        image_repository=UploadedImageRepository(db_session),
        image_storage=backend,
        questionnaire_repository=QuestionnaireRepository(db_session),
        derived_asset_repository=(
            AnalysisDerivedAssetRepository(db_session) if with_derived else None
        ),
        pose_image_repository=PoseImageRepository(db_session) if with_derived else None,
    )


class TestGetVisualEvidenceDerived:
    def test_nonexistent_analysis_raises_not_found(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        service = _make_service(db_session, tmp_path)

        with pytest.raises(NotFoundError):
            service.get_visual_evidence_derived(uuid.uuid4(), uuid.uuid4())

    def test_non_owner_raises_not_found(self, db_session: Session, tmp_path: Path) -> None:
        analysis, _pose_image = _make_phase2_analysis(db_session)
        service = _make_service(db_session, tmp_path)

        with pytest.raises(NotFoundError):
            service.get_visual_evidence_derived(uuid.uuid4(), analysis.id)

    def test_empty_when_no_derived_assets_exist(self, db_session: Session, tmp_path: Path) -> None:
        analysis, _pose_image = _make_phase2_analysis(db_session)
        service = _make_service(db_session, tmp_path)

        assert service.get_visual_evidence_derived(analysis.user_id, analysis.id) == []

    def test_empty_when_repository_not_wired(self, db_session: Session, tmp_path: Path) -> None:
        """Backward-compat: every construction site predating Phase 9 passes
        no `derived_asset_repository` — must degrade to an empty list, not error."""
        analysis, _pose_image = _make_phase2_analysis(db_session)
        service = _make_service(db_session, tmp_path, with_derived=False)

        assert service.get_visual_evidence_derived(analysis.user_id, analysis.id) == []

    def test_returns_signed_url_descriptors_for_generated_assets_only(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session)
        asset_repo = AnalysisDerivedAssetRepository(db_session)
        generated = asset_repo.create_generated(
            analysis.id, "eyes", pose_image.id, "crop", "derived/eyes-crop.png"
        )
        asset_repo.create_failed(analysis.id, "jaw", pose_image.id, "crop")
        service = _make_service(db_session, tmp_path)

        descriptors = service.get_visual_evidence_derived(analysis.user_id, analysis.id)

        assert len(descriptors) == 1
        descriptor = descriptors[0]
        assert descriptor["asset_id"] == str(generated.id)
        assert descriptor["feature"] == "eyes"
        assert descriptor["asset_type"] == "crop"
        assert descriptor["source_pose"] == "FRONT_FACE"
        assert "expires_at" in descriptor
        assert "url" in descriptor
        # Never a raw storage key.
        assert descriptor["url"] != "derived/eyes-crop.png"
        assert "storage_reference" not in descriptor

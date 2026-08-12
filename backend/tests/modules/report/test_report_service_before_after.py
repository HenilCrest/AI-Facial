"""Tests for `ReportService.get_before_after_status`/`request_before_after_retry`
(P2-BA-008/010)."""

import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.capture.repository import PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report.repository import ReportFileRepository
from app.modules.report.service import ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository


def _make_phase2_analysis(
    db_session: Session, *, is_unlocked: bool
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


def _make_service(db_session: Session, tmp_path: Path) -> ReportService:
    backend = LocalFilesystemStorage(tmp_path)
    return ReportService(
        analysis_repository=FacialAnalysisRepository(db_session),
        report_file_repository=ReportFileRepository(db_session),
        storage=ReportStorage(backend),
        image_repository=UploadedImageRepository(db_session),
        image_storage=backend,
        questionnaire_repository=QuestionnaireRepository(db_session),
        pose_image_repository=PoseImageRepository(db_session),
        before_after_repository=BeforeAfterAssetRepository(db_session),
    )


class TestGetBeforeAfterStatus:
    def test_nonexistent_analysis_raises_not_found(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        service = _make_service(db_session, tmp_path)

        with pytest.raises(NotFoundError):
            service.get_before_after_status(uuid.uuid4(), uuid.uuid4())

    def test_no_attempts_returns_empty_map(self, db_session: Session, tmp_path: Path) -> None:
        analysis, _pose = _make_phase2_analysis(db_session, is_unlocked=True)
        service = _make_service(db_session, tmp_path)

        assert service.get_before_after_status(analysis.user_id, analysis.id) == {}

    def test_locked_report_exposes_only_available_and_locked(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, is_unlocked=False)
        BeforeAfterAssetRepository(db_session).start_attempt(
            analysis.id, analysis.user_id, "hair", pose_image.id
        )
        service = _make_service(db_session, tmp_path)

        status_map = service.get_before_after_status(analysis.user_id, analysis.id)

        assert status_map == {"hair": {"available": True, "is_locked": True}}

    def test_unlocked_failed_attempt_exposes_generic_failure_message(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        asset = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        repo.mark_failed(asset, failure_reason="internal provider timeout detail")
        service = _make_service(db_session, tmp_path)

        status_map = service.get_before_after_status(analysis.user_id, analysis.id)

        assert status_map["hair"]["status"] == "failed"
        assert status_map["hair"]["failure_message"] == "This visualization could not be generated."
        # Internal failure detail never reaches the API boundary.
        assert "internal provider timeout detail" not in str(status_map)

    def test_unlocked_generated_attempt_exposes_before_after_and_label(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, is_unlocked=True)
        (tmp_path / "poses").mkdir(parents=True, exist_ok=True)
        (tmp_path / "poses" / "front.jpg").write_bytes(b"original")
        repo = BeforeAfterAssetRepository(db_session)
        asset = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        repo.mark_generated(
            asset,
            storage_reference="generated/hair-1.png",
            provider="stub",
            provider_model_version="v1",
            generation_params={},
        )
        service = _make_service(db_session, tmp_path)

        status_map = service.get_before_after_status(analysis.user_id, analysis.id)

        entry = status_map["hair"]
        assert entry["status"] == "generated"
        assert entry["before"]["asset_id"] == str(pose_image.id)
        assert entry["after"]["asset_id"] == str(asset.id)
        assert entry["after"]["label"] == "AI-generated / simulated"
        assert "url" in entry["before"]
        assert "url" in entry["after"]


class TestRequestBeforeAfterRetry:
    def test_unrecognized_feature_raises_not_found(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, _pose = _make_phase2_analysis(db_session, is_unlocked=True)
        service = _make_service(db_session, tmp_path)

        with pytest.raises(NotFoundError):
            service.request_before_after_retry(analysis.user_id, analysis.id, "forehead")

    def test_no_prior_attempt_raises_conflict(self, db_session: Session, tmp_path: Path) -> None:
        analysis, _pose = _make_phase2_analysis(db_session, is_unlocked=True)
        service = _make_service(db_session, tmp_path)

        with pytest.raises(ConflictError):
            service.request_before_after_retry(analysis.user_id, analysis.id, "hair")

    def test_generated_status_raises_conflict(self, db_session: Session, tmp_path: Path) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        asset = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        repo.mark_generated(
            asset,
            storage_reference="generated/hair-1.png",
            provider="stub",
            provider_model_version=None,
            generation_params={},
        )
        service = _make_service(db_session, tmp_path)

        with pytest.raises(ConflictError):
            service.request_before_after_retry(analysis.user_id, analysis.id, "hair")

    def test_failed_status_starts_a_new_attempt(self, db_session: Session, tmp_path: Path) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        first = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        repo.mark_failed(first, failure_reason="x")
        service = _make_service(db_session, tmp_path)

        state = service.request_before_after_retry(analysis.user_id, analysis.id, "hair")

        assert state.just_created is True
        assert state.status == "generating"
        assert state.asset_id != first.id

    def test_generating_status_is_an_idempotent_noop(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        in_flight = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        service = _make_service(db_session, tmp_path)

        state = service.request_before_after_retry(analysis.user_id, analysis.id, "hair")

        assert state.just_created is False
        assert state.asset_id == in_flight.id

    def test_does_not_require_unlock(self, db_session: Session, tmp_path: Path) -> None:
        """BLK-24: retry is about generation, not visibility."""
        analysis, pose_image = _make_phase2_analysis(db_session, is_unlocked=False)
        repo = BeforeAfterAssetRepository(db_session)
        failed = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        repo.mark_failed(failed, failure_reason="x")
        service = _make_service(db_session, tmp_path)

        state = service.request_before_after_retry(analysis.user_id, analysis.id, "hair")

        assert state.just_created is True


class TestGetBeforeAfterAvailability:
    """P2-DASH-001: `before_after_available` batch lookup for the dashboard list."""

    def test_legacy_analysis_never_available(self, db_session: Session, tmp_path: Path) -> None:
        legacy = FacialAnalysis(
            user_id=uuid.uuid4(),
            questionnaire_response_id=uuid.uuid4(),
            uploaded_image_id=uuid.uuid4(),
            schema_version="1.0",
        )
        service = _make_service(db_session, tmp_path)

        available = service.get_before_after_availability([legacy])

        assert available == set()

    def test_phase2_analysis_with_no_attempts_is_not_available(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, _pose = _make_phase2_analysis(db_session, is_unlocked=True)
        service = _make_service(db_session, tmp_path)

        available = service.get_before_after_availability([analysis])

        assert available == set()

    def test_phase2_analysis_with_any_attempt_is_available(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        service = _make_service(db_session, tmp_path)

        available = service.get_before_after_availability([analysis])

        assert available == {analysis.id}

    def test_no_before_after_repository_degrades_to_empty_set(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        backend = LocalFilesystemStorage(tmp_path)
        service_without_before_after = ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=ReportFileRepository(db_session),
            storage=ReportStorage(backend),
            image_repository=UploadedImageRepository(db_session),
            image_storage=backend,
            questionnaire_repository=QuestionnaireRepository(db_session),
        )

        available = service_without_before_after.get_before_after_availability([analysis])

        assert available == set()

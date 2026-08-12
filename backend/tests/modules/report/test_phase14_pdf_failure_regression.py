"""P2-ERR-006 (Phase 14): PDF generation failure handling regression.

`PHASE2_ARCHITECTURE.md` §21: PDF generation failure handling is
"unchanged from Phase 1 — on-screen report remains viewable independent
of PDF export, unchanged from Phase 1" even "now under Phase 2's larger
content volume." `test_report_service.py::TestRenderAndStore::
test_rendering_failure_marks_failed_without_touching_analysis` already
covers this for a legacy analysis; this file re-runs the same
failure-injection against a Phase 2 (seven-pose, scored) analysis using
the existing `phase2_service`/`_make_phase2_analysis` fixture pattern.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.core.report_features import REPORT_FEATURES
from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.feature_scores import build_feature_score, write_feature_scores
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.capture.repository import PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report import service as report_service_module
from app.modules.report.pdf_generator import ReportGenerationError
from app.modules.report.repository import ReportFileRepository
from app.modules.report.service import ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


def _full_feature_scores() -> dict[str, Any]:
    return write_feature_scores(
        {
            feature: build_feature_score(
                scoring_status="scorable_with_score",
                score=70.0,
                confidence="Medium",
                signals=["symmetry"],
                measurements_used=["measurement-1"],
                poses_used=["FRONT_FACE"],
                explanation_inputs={},
            )
            for feature in REPORT_FEATURES
        }
    )


def _make_phase2_analysis(
    db_session: Session, user: User, backend: LocalFilesystemStorage, *, is_unlocked: bool = True
) -> tuple[FacialAnalysis, PoseImage]:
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
    backend.save(pose_image.storage_reference, make_synthetic_face_bytes())

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="phase2-v1",
        status="completed",
        analysis_content={key: {"summary": f"{key} summary."} for key in REPORT_FEATURES},
        feature_scores=_full_feature_scores(),
        overall_score=75.0,
        overall_confidence="High",
        scoring_version="phase2-v1",
    )
    if is_unlocked:
        analysis.is_unlocked = True
        analysis.unlocked_at = datetime.now(UTC)
    db_session.add(analysis)
    db_session.flush()
    return analysis, pose_image


@pytest.fixture()
def phase2_service(
    db_session: Session, tmp_path: Path
) -> tuple[ReportService, LocalFilesystemStorage]:
    backend = LocalFilesystemStorage(tmp_path)
    service = ReportService(
        analysis_repository=FacialAnalysisRepository(db_session),
        report_file_repository=ReportFileRepository(db_session),
        storage=ReportStorage(backend),
        image_repository=UploadedImageRepository(db_session),
        image_storage=backend,
        questionnaire_repository=QuestionnaireRepository(db_session),
        derived_asset_repository=AnalysisDerivedAssetRepository(db_session),
        pose_image_repository=PoseImageRepository(db_session),
        before_after_repository=BeforeAfterAssetRepository(db_session),
    )
    return service, backend


class TestPhase2PdfGenerationFailureLeavesOnScreenReportViewable:
    def test_rendering_failure_marks_failed_without_touching_the_analysis(
        self,
        db_session: Session,
        phase2_service: tuple[ReportService, LocalFilesystemStorage],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        service, backend = phase2_service
        owner = _make_user(db_session)
        analysis, _pose_image = _make_phase2_analysis(db_session, owner, backend)
        state = service.get_download(owner.id, analysis.id)

        def _boom(**_kwargs: object) -> bytes:
            raise ReportGenerationError("simulated Phase 2 rendering failure")

        monkeypatch.setattr(report_service_module, "generate_report_pdf", _boom)

        service.render_and_store(state.report_file.id, analysis.id)

        db_session.refresh(state.report_file)
        db_session.refresh(analysis)
        assert state.report_file.status == "failed"
        # Core `facial_analyses` row, including all Phase 2 scoring/content
        # columns, is completely untouched by the PDF failure.
        assert analysis.status == "completed"
        assert analysis.is_unlocked is True
        assert analysis.feature_scores is not None
        assert analysis.overall_score == 75.0
        assert analysis.analysis_content is not None

        # The on-screen report reads only the analysis row (`get_report_detail`),
        # never `report_files` — it stays fully viewable regardless of the
        # PDF failure above.
        on_screen = service.get_report_detail(owner.id, analysis.id)
        assert on_screen.analysis_content == analysis.analysis_content
        assert on_screen.feature_scores == analysis.feature_scores
        assert on_screen.overall_score == 75.0

    def test_failed_render_is_retryable_without_rerunning_cv_or_scoring(
        self,
        db_session: Session,
        phase2_service: tuple[ReportService, LocalFilesystemStorage],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A retried PDF generation after a failure succeeds independently —
        it never needs the CV/scoring stages (already-committed columns on
        the analysis row) to re-run."""
        service, backend = phase2_service
        owner = _make_user(db_session)
        analysis, _pose_image = _make_phase2_analysis(db_session, owner, backend)
        state = service.get_download(owner.id, analysis.id)

        def _boom(**_kwargs: object) -> bytes:
            raise ReportGenerationError("simulated Phase 2 rendering failure")

        monkeypatch.setattr(report_service_module, "generate_report_pdf", _boom)
        service.render_and_store(state.report_file.id, analysis.id)
        db_session.refresh(state.report_file)
        assert state.report_file.status == "failed"
        # `get_latest` orders by `created_at DESC` with no secondary
        # tiebreaker (`report/repository.py`) — back-date the failed row
        # so the retry's newly-created row is unambiguously "latest",
        # rather than this test flaking on same-millisecond timestamps.
        state.report_file.created_at = datetime.now(UTC) - timedelta(seconds=5)
        db_session.flush()

        # Retry: same analysis row (its scoring/measurements columns
        # untouched by the prior PDF failure), real PDF generator restored.
        monkeypatch.undo()
        retry_state = service.get_download(owner.id, analysis.id)
        assert retry_state.report_file.id != state.report_file.id

        service.render_and_store(retry_state.report_file.id, analysis.id)

        refreshed = ReportFileRepository(db_session).get_latest_generated(analysis.id)
        assert refreshed is not None
        assert service.read_pdf_bytes(refreshed).startswith(b"%PDF")
        db_session.refresh(analysis)
        assert analysis.feature_scores is not None
        assert analysis.overall_score == 75.0

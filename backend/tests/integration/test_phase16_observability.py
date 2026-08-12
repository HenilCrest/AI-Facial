"""Phase 16 (P2-OBS-005): failure/retry counters wired to real stage
failures, verified against the exact failure-injection setups Phase 14's
own test suites already use for each stage (P2-ERR-007) — this file's
whole job is to re-run those same injections and additionally assert the
counter each one is supposed to move, per P2-OBS-005's Testing Notes
("verify counters increment correctly during Phase 14's failure-injection
tests").

Timing (`stage_timer`, P2-OBS-002/003/004) and the plain "does this log a
line" behavior are covered directly in `tests/core/test_observability.py`
and don't need re-proving stage by stage here.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

import app.modules.analysis.before_after_generation as before_after_generation_module
from app.core.config import Settings
from app.core.observability import get_stage_metrics, reset_stage_metrics
from app.core.report_features import REPORT_FEATURES
from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.ai.retry import LLMStageExhaustedError, call_with_retry
from app.modules.analysis.before_after_generation import generate_before_after_for_analysis
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.feature_scores import build_feature_score, write_feature_scores
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.capture.service import CaptureService
from app.modules.capture.storage import PoseImageStorage
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report import service as report_service_module
from app.modules.report.enrichment import enrich_analysis_content
from app.modules.report.pdf_generator import ReportGenerationError
from app.modules.report.repository import ReportFileRepository
from app.modules.report.service import ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository
from tests.modules.analysis import test_phase14_error_recovery as cv_scoring_fixtures
from tests.modules.analysis.cv.conftest import make_blank_image_bytes, make_synthetic_face_bytes
from tests.modules.capture.test_service import _VALIDATION_CONFIG


@pytest.fixture(autouse=True)
def _clean_counters() -> None:
    reset_stage_metrics()
    yield
    reset_stage_metrics()


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


class TestPoseValidationFailureCounter:
    """Reruns `tests/modules/capture/test_service.py::
    TestRunValidationPipeline::test_bad_photo_resolves_to_rejected`'s exact
    injection (a blank, faceless photo) and asserts the P2-OBS-005 counter
    it should move."""

    def test_rejected_pose_increments_the_pose_validation_failure_counter(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        backend = LocalFilesystemStorage(tmp_path)
        service = CaptureService(
            db_session,
            PoseCaptureSetRepository(db_session),
            PoseImageRepository(db_session),
            PoseImageStorage(backend),
        )
        user = _make_user(db_session)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        submission = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_blank_image_bytes(300),
            "image/jpeg",
        )

        service.run_validation_pipeline(
            submission.pose_image_id,
            user.id,
            submission.clean_bytes,
            submission.mime_type,
            _VALIDATION_CONFIG,
        )

        assert get_stage_metrics()["pose_validation"]["failures"] == 1

    def test_valid_pose_does_not_increment_the_failure_counter(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        backend = LocalFilesystemStorage(tmp_path)
        service = CaptureService(
            db_session,
            PoseCaptureSetRepository(db_session),
            PoseImageRepository(db_session),
            PoseImageStorage(backend),
        )
        user = _make_user(db_session)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        submission = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_synthetic_face_bytes(400),
            "image/jpeg",
        )

        service.run_validation_pipeline(
            submission.pose_image_id,
            user.id,
            submission.clean_bytes,
            submission.mime_type,
            _VALIDATION_CONFIG,
        )

        assert get_stage_metrics() == {}


class TestPhase2CvAndScoringFailureCounters:
    """Reruns the exact CV-stage and scoring-stage injections from
    `test_phase14_error_recovery.py` and asserts the counters they move."""

    def test_cv_stage_failure_increments_phase2_cv_fusion_counter(
        self, db_session: Session
    ) -> None:
        analysis, storage_contents = cv_scoring_fixtures._make_frozen_phase2_analysis(db_session)
        ref = next(iter(storage_contents))
        storage = cv_scoring_fixtures.FakeMultiKeyStorage(
            storage_contents, unreadable_keys=frozenset({ref})
        )
        settings = Settings(cv_single_pose_exception_policy="fail_analysis")
        service = cv_scoring_fixtures._make_phase2_service(db_session, storage, settings)

        service.run_pipeline(analysis.id)

        metrics = get_stage_metrics()
        assert metrics["phase2_cv_fusion"]["failures"] == 1
        # The one unreadable pose is also a per-pose CV failure.
        assert metrics["phase2_cv_per_pose"]["failures"] == 1

    def test_scoring_stage_exception_increments_phase2_scoring_counter(
        self, db_session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        analysis, storage_contents = cv_scoring_fixtures._make_frozen_phase2_analysis(db_session)
        settings = Settings(cv_single_pose_exception_policy="graceful_degrade")
        service = cv_scoring_fixtures._make_phase2_service(
            db_session, cv_scoring_fixtures.FakeMultiKeyStorage(storage_contents), settings
        )

        def _boom(*args: object, **kwargs: object) -> None:
            raise RuntimeError("simulated scoring pipeline bug")

        monkeypatch.setattr(
            cv_scoring_fixtures.analysis_service_module, "run_phase2_scoring_pipeline", _boom
        )

        service.run_pipeline(analysis.id)

        assert get_stage_metrics()["phase2_scoring"]["failures"] == 1


class TestLegacyLlmRetryCounters:
    """Reruns `ai/test_retry.py`'s own scenarios and asserts the P2-OBS-005
    counters `call_with_retry` now records (also exercised end-to-end via
    `test_phase14_error_recovery.py::TestLegacyLlmRetryIndependentOfCvStage`).
    """

    def test_a_single_retry_that_then_succeeds_increments_retries_only(self) -> None:
        call_count = 0

        def attempt() -> str:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                from app.modules.analysis.ai.llm_client import LLMTimeoutError

                raise LLMTimeoutError("timed out")
            return "ok"

        call_with_retry(attempt, sleep=lambda _seconds: None)

        metrics = get_stage_metrics()
        assert metrics["llm_narrative"] == {"failures": 0, "retries": 1}

    def test_exhausting_both_attempts_increments_both_counters(self) -> None:
        from app.modules.analysis.ai.llm_client import LLMTimeoutError

        def attempt() -> str:
            raise LLMTimeoutError("timed out")

        with pytest.raises(LLMStageExhaustedError):
            call_with_retry(attempt, sleep=lambda _seconds: None)

        metrics = get_stage_metrics()
        assert metrics["llm_narrative"] == {"failures": 1, "retries": 1}


class TestReportEnrichmentCounters:
    """Reruns `test_enrichment.py`'s own scenarios and asserts the
    P2-OBS-005 counters `enrich_analysis_content` now records."""

    class _FakeClient:
        def __init__(self, responses: list[object]) -> None:
            self._responses = list(responses)

        def generate(self, prompt_text: str) -> str:
            response = self._responses.pop(0)
            if isinstance(response, Exception):
                raise response
            assert isinstance(response, str)
            return response

    def _valid_response_json(self) -> str:
        keys = [
            "hair",
            "brows",
            "eyes",
            "nose",
            "cheeks",
            "jaw",
            "lips",
            "chin",
            "skin",
            "neck",
            "ears",
        ]
        return json.dumps({key: {"summary": f"{key} summary."} for key in keys})

    def test_recovering_on_retry_increments_retries_only(self) -> None:
        client = self._FakeClient(["not valid json", self._valid_response_json()])

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is not None
        assert get_stage_metrics()["report_enrichment"] == {"failures": 0, "retries": 1}

    def test_exhausting_both_attempts_increments_both_counters(self) -> None:
        client = self._FakeClient(["not valid json", "still not valid json"])

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is None
        assert get_stage_metrics()["report_enrichment"] == {"failures": 1, "retries": 1}


class TestBeforeAfterGenerationFailureCounter:
    """Reruns `test_before_after_generation.py`'s stub-provider scenario
    (BLK-07: no provider selected, so every real attempt currently settles
    `failed`) and asserts the P2-OBS-005 counter it moves."""

    @pytest.fixture(autouse=True)
    def _patch_session(self, db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
        class _SharedTestSession:
            def __init__(self, inner: Session) -> None:
                self._inner = inner

            def __getattr__(self, name: str) -> object:
                return getattr(self._inner, name)

            def close(self) -> None:
                return None

            def commit(self) -> None:
                self._inner.flush()

            def rollback(self) -> None:
                self._inner.flush()

        monkeypatch.setattr(
            before_after_generation_module,
            "SessionLocal",
            lambda: _SharedTestSession(db_session),
        )

    def _settings(self, tmp_path: Path) -> Settings:
        return Settings(
            database_url="unused",
            session_secret="unused",
            local_storage_root=str(tmp_path),
            r2_account_id=None,
            r2_access_key_id=None,
            r2_secret_access_key=None,
            r2_images_bucket_name=None,
        )

    def _make_phase2_analysis(
        self, db_session: Session, tmp_path: Path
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
        image_path = tmp_path / "poses" / "front.jpg"
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(b"original-pose-bytes")
        analysis = FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=response.id,
            pose_capture_set_id=capture_set.id,
            schema_version="phase2-v1",
            status="completed",
            analysis_content={"hair": {"recommendations": ["Try a shorter, textured cut."]}},
        )
        db_session.add(analysis)
        db_session.flush()
        return analysis, pose_image

    def test_stub_provider_failure_increments_the_before_after_counter(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, _pose = self._make_phase2_analysis(db_session, tmp_path)

        generate_before_after_for_analysis(analysis.id, self._settings(tmp_path))

        latest = BeforeAfterAssetRepository(db_session).list_latest_by_analysis(analysis.id)
        assert latest["hair"].status == "failed"
        assert get_stage_metrics()["before_after_generation"]["failures"] == 1


class TestPdfGenerationFailureCounter:
    """Reruns `test_phase14_pdf_failure_regression.py`'s exact injection
    and asserts the P2-OBS-005 counter it moves."""

    def _full_feature_scores(self) -> dict[str, Any]:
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

    def test_rendering_failure_increments_the_pdf_generation_counter(
        self, db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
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
        owner = _make_user(db_session)
        response = QuestionnaireResponse(
            user_id=owner.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        capture_set = PoseCaptureSet(user_id=owner.id)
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
            user_id=owner.id,
            questionnaire_response_id=response.id,
            pose_capture_set_id=capture_set.id,
            schema_version="phase2-v1",
            status="completed",
            analysis_content={key: {"summary": f"{key} summary."} for key in REPORT_FEATURES},
            feature_scores=self._full_feature_scores(),
            overall_score=75.0,
            overall_confidence="High",
            scoring_version="phase2-v1",
            is_unlocked=True,
            unlocked_at=datetime.now(UTC),
        )
        db_session.add(analysis)
        db_session.flush()
        state = service.get_download(owner.id, analysis.id)

        def _boom(**_kwargs: object) -> bytes:
            raise ReportGenerationError("simulated Phase 2 rendering failure")

        monkeypatch.setattr(report_service_module, "generate_report_pdf", _boom)

        service.render_and_store(state.report_file.id, analysis.id)

        assert get_stage_metrics()["pdf_generation"]["failures"] == 1

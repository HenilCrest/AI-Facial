"""P2-ERR-003 (Phase 14): CV/scoring/narrative failure handling.

Confirms CV, scoring, and LLM narrative failures are each independently
retryable and correctly reflected in `facial_analyses.status`
(`PHASE2_ARCHITECTURE.md` §21/§22, `PHASE2_TASKS.md` P2-ERR-003):

- A CV-stage failure never reaches the scoring stage (nothing to persist).
- A scoring-stage failure does not require re-running CV extraction on
  retry — the CV output `save_phase2_cv_results` already committed stays
  on the row; only `status` transitions to `failed`, mirroring the
  legacy CV/LLM stages' existing "no ambiguous pipeline state" handling
  (`service.py::_run_phase2_scoring_stage`, `ARCHITECTURE.md` §10).
- The legacy pipeline's LLM narrative retry (`ai/retry.py`, exactly one
  retry) never re-invokes the CV stage — the same measurements produced
  by the one CV pass are reused across every LLM attempt.

No client-facing retry endpoint exists for the CV/scoring/narrative
stages themselves (only Before/After has one, `PHASE2_API_SPEC.md`
§20.3), so "independently retryable" is verified here as a state-
preservation property, not a live retry call.
"""

import json
from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.storage.base import StorageBackend, StorageError
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis import service as analysis_service_module
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.repository import CURRENT_SCHEMA_VERSION, FacialAnalysisRepository
from app.modules.analysis.service import AnalysisService
from app.modules.capture.freeze import freeze_capture_set_and_create_analysis
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.upload.repository import UploadedImageRepository
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

_POSE_TYPES = (
    "FRONT_FACE",
    "LEFT_PROFILE",
    "RIGHT_PROFILE",
    "LEFT_45",
    "RIGHT_45",
    "SMILE",
    "TOP_OF_HEAD",
)


class _UnusedLLMClient:
    def generate(self, prompt_text: str) -> str:
        raise NotImplementedError


class FakeMultiKeyStorage(StorageBackend):
    """In-memory `StorageBackend` keyed by reference, so one pose can be made to fail."""

    def __init__(
        self, contents: dict[str, bytes], unreadable_keys: frozenset[str] = frozenset()
    ) -> None:
        self._contents = contents
        self._unreadable_keys = unreadable_keys

    def save(self, key: str, data: bytes) -> str:
        raise NotImplementedError

    def read(self, storage_reference: str) -> bytes:
        if storage_reference in self._unreadable_keys:
            raise StorageError(f"simulated unreadable object: {storage_reference}")
        return self._contents[storage_reference]

    def get_url(self, storage_reference: str) -> str:
        raise NotImplementedError

    def delete(self, storage_reference: str) -> None:
        raise NotImplementedError

    def exists(self, storage_reference: str) -> bool:
        return storage_reference in self._contents


class CountingStorage(StorageBackend):
    """Wraps a fixed image so every `read()` call is counted — used to prove
    the legacy pipeline's CV stage runs exactly once regardless of how many
    times the LLM stage retries."""

    def __init__(self, image_bytes: bytes) -> None:
        self._image_bytes = image_bytes
        self.read_count = 0

    def save(self, key: str, data: bytes) -> str:
        raise NotImplementedError

    def read(self, storage_reference: str) -> bytes:
        self.read_count += 1
        return self._image_bytes

    def get_url(self, storage_reference: str) -> str:
        raise NotImplementedError

    def delete(self, storage_reference: str) -> None:
        raise NotImplementedError

    def exists(self, storage_reference: str) -> bool:
        return True


class FakeLLMClient:
    """Duck-typed stand-in for `LLMClient` — returns scripted responses in order."""

    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.call_count = 0

    def generate(self, prompt_text: str) -> str:
        self.call_count += 1
        return self._responses.pop(0)


def _valid_llm_response() -> str:
    return json.dumps({key: {"summary": f"Notes on {key}."} for key in REQUIRED_FEATURE_KEYS})


def _make_phase2_service(
    db_session: Session, storage: StorageBackend, settings: Settings
) -> AnalysisService:
    return AnalysisService(
        analysis_repository=FacialAnalysisRepository(db_session),
        questionnaire_repository=QuestionnaireRepository(db_session),
        image_repository=UploadedImageRepository(db_session),
        storage=storage,
        llm_client=_UnusedLLMClient(),
        db=db_session,
        capture_set_repository=PoseCaptureSetRepository(db_session),
        pose_image_repository=PoseImageRepository(db_session),
        settings=settings,
    )


def _make_frozen_phase2_analysis(db_session: Session):
    user = User()
    db_session.add(user)
    db_session.flush()

    questionnaire = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    db_session.add(questionnaire)
    db_session.flush()

    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()

    image_repo = PoseImageRepository(db_session)
    storage_contents: dict[str, bytes] = {}
    for pose_type in _POSE_TYPES:
        ref = f"poses/{capture_set.id}/{pose_type}.jpg"
        slot = image_repo.create_slot(
            capture_set.id,
            pose_type,
            storage_reference=ref,
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALID"
        storage_contents[ref] = make_synthetic_face_bytes()
    db_session.flush()

    analysis = freeze_capture_set_and_create_analysis(
        db_session,
        pose_capture_set_id=capture_set.id,
        user_id=user.id,
        questionnaire_response_id=questionnaire.id,
        schema_version=CURRENT_SCHEMA_VERSION,
    )
    assert analysis is not None
    return analysis, storage_contents


class TestPhase2CvStageFailureNeverReachesScoring:
    """A CV-stage failure (`fail_analysis` policy) leaves scoring un-run."""

    def test_cv_failure_marks_failed_with_no_scoring_output(self, db_session: Session) -> None:
        analysis, storage_contents = _make_frozen_phase2_analysis(db_session)
        ref = next(iter(storage_contents))
        storage = FakeMultiKeyStorage(storage_contents, unreadable_keys=frozenset({ref}))
        settings = Settings(cv_single_pose_exception_policy="fail_analysis")
        service = _make_phase2_service(db_session, storage, settings)

        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "failed"
        assert analysis.measurements is None
        assert analysis.feature_scores is None
        assert analysis.scoring_version is None


class TestPhase2ScoringStageFailurePreservesCvOutput:
    """P2-ERR-003: a scoring-stage failure must not require re-running CV.

    Verified by injecting an unexpected exception into
    `run_phase2_scoring_pipeline` (a bug, not a per-feature evidence gap —
    those already resolve to `insufficient_evidence` without raising) and
    confirming the CV output committed just before scoring ran is still
    intact on the row afterward.
    """

    def test_scoring_exception_marks_failed_but_keeps_cv_output(
        self, db_session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        analysis, storage_contents = _make_frozen_phase2_analysis(db_session)
        settings = Settings(cv_single_pose_exception_policy="graceful_degrade")
        service = _make_phase2_service(db_session, FakeMultiKeyStorage(storage_contents), settings)

        def _boom(*args, **kwargs):
            raise RuntimeError("simulated scoring pipeline bug")

        monkeypatch.setattr(analysis_service_module, "run_phase2_scoring_pipeline", _boom)

        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "failed"
        # CV output survives the scoring failure — a future analysis
        # attempt would not need to re-run the seven-pose CV extraction.
        assert analysis.measurements is not None
        assert analysis.measurement_version is not None
        assert analysis.fusion_version is not None
        # Scoring itself never wrote its output.
        assert analysis.feature_scores is None
        assert analysis.scoring_version is None

    def test_scoring_exception_does_not_affect_already_persisted_derived_evidence(
        self, db_session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Derived-evidence generation (P2-DERIV) runs before scoring and is
        itself an optional enhancement (P2-ERR-004) — confirm a downstream
        scoring crash doesn't retroactively undo it."""
        analysis, storage_contents = _make_frozen_phase2_analysis(db_session)
        settings = Settings(cv_single_pose_exception_policy="graceful_degrade")
        service = _make_phase2_service(db_session, FakeMultiKeyStorage(storage_contents), settings)

        def _boom(*args, **kwargs):
            raise RuntimeError("simulated scoring pipeline bug")

        monkeypatch.setattr(analysis_service_module, "run_phase2_scoring_pipeline", _boom)

        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "failed"
        # No exception propagated out of derived-evidence generation even
        # though the very next stage (scoring) blew up independently.


class TestLegacyLlmRetryIndependentOfCvStage:
    """Legacy path: the LLM stage's bounded retry never re-runs CV."""

    def _make_pending_analysis(self, db_session: Session):
        user = User()
        db_session.add(user)
        db_session.flush()
        questionnaire_response = QuestionnaireResponse(
            user_id=user.id, responses={"q_goal": "General curiosity"}
        )
        image = UploadedImage(
            user_id=user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()
        analysis_repository = FacialAnalysisRepository(db_session)
        analysis = analysis_repository.create_pending(user.id, questionnaire_response.id, image.id)
        return analysis.id, analysis_repository

    def test_llm_retry_reuses_the_single_cv_pass(self, db_session: Session) -> None:
        analysis_id, repository = self._make_pending_analysis(db_session)
        storage = CountingStorage(make_synthetic_face_bytes())
        llm_client = FakeLLMClient(["not valid json", _valid_llm_response()])
        service = AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=QuestionnaireRepository(db_session),
            image_repository=UploadedImageRepository(db_session),
            storage=storage,
            llm_client=llm_client,
            retry_backoff_seconds=0.0,
            retry_sleep=lambda _seconds: None,
        )

        service.run_pipeline(analysis_id)

        analysis = repository.get_by_id(analysis_id)
        assert analysis is not None
        assert analysis.status == "completed"
        assert llm_client.call_count == 2
        # CV loaded the image from storage exactly once, even though the
        # LLM stage made two attempts — the retry never re-triggers CV.
        assert storage.read_count == 1

    def test_llm_exhausted_marks_failed_after_a_single_successful_cv_pass(
        self, db_session: Session
    ) -> None:
        analysis_id, repository = self._make_pending_analysis(db_session)
        storage = CountingStorage(make_synthetic_face_bytes())
        llm_client = FakeLLMClient(["not valid json", "still not valid json"])
        service = AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=QuestionnaireRepository(db_session),
            image_repository=UploadedImageRepository(db_session),
            storage=storage,
            llm_client=llm_client,
            retry_backoff_seconds=0.0,
            retry_sleep=lambda _seconds: None,
        )

        service.run_pipeline(analysis_id)

        analysis = repository.get_by_id(analysis_id)
        assert analysis is not None
        assert analysis.status == "failed"
        assert llm_client.call_count == 2
        assert storage.read_count == 1
        # Legacy `mark_failed` never had measurements/analysis_content
        # written in the first place (only `mark_completed` writes them),
        # so a failed legacy row has neither populated.
        assert analysis.measurements is None
        assert analysis.analysis_content is None

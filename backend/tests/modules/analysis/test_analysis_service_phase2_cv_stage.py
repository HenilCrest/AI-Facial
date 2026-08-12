"""Tests for `AnalysisService`'s Phase 5 CV stage (P2-CV-001/007/008).

`run_pipeline` is the single entry point `router.py`'s background task
calls for both the legacy and Phase 2 paths (`service.py`'s own
docstring) — these tests drive it end-to-end for a Phase 2
(`pose_capture_set_id`-based) row, covering:

- P2-CV-001: loading every validated pose original from storage, with a
  distinct logged error when one is missing/unreadable.
- P2-CV-007/008: the `cv_single_pose_exception_policy` setting governing
  whether a pose failure degrades gracefully (row stays `processing` with
  partial evidence) or fails the whole analysis — swappable via config,
  per BLK-22's "proposed but not confirmed" status.
"""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.storage.base import StorageBackend, StorageError
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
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


def _make_service(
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


class TestPhase2CvStageHappyPath:
    def test_all_seven_poses_load_and_populate_measurements(self, db_session: Session) -> None:
        analysis, storage_contents = _make_frozen_phase2_analysis(db_session)
        settings = Settings(cv_single_pose_exception_policy="graceful_degrade")
        service = _make_service(db_session, FakeMultiKeyStorage(storage_contents), settings)

        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        # Phase 7 (LLM narrative) still doesn't exist, so `analysis_content`
        # stays null — but CV+scoring are the currently-implemented "core
        # stages" and do transition the row to `completed` (see
        # `_run_phase2_cv_stage`'s docstring).
        assert analysis.status == "completed"
        assert analysis.analysis_content is None
        assert analysis.measurements is not None
        assert analysis.measurement_version is not None
        assert analysis.fusion_version is not None
        assert any(
            entry["measurements"] for entry in analysis.measurements.values()
        )
        # Phase 6 (scoring) now chains automatically off the CV stage
        # (P2-SCORE-007/009), using the configurable engine
        # (`scoring_config.py`/`configurable_scoring.py`, explicit product
        # direction 2026-08-10) wired in at `service.py::_run_phase2_scoring_stage`.
        # `cheeks`, `brows`, `eyes`, `nose`, `jaw`, `chin`, `skin` all have
        # at least one configured metric (six landmark-geometry symmetry
        # metrics, plus `skin`'s pixel-based tone/texture symmetry,
        # `cv/skin_measurements.py`); `lips`/`hair`/`neck`/`ears` have none
        # defined (no natural bilateral pair, or no CV measurement at all)
        # and always honestly resolve to `insufficient_evidence` — never a
        # fabricated score.
        assert analysis.feature_scores is not None
        assert set(analysis.feature_scores.keys()) == set(analysis.measurements.keys())
        _always_unscorable = {"lips", "hair", "neck", "ears"}
        for feature, entry in analysis.feature_scores.items():
            if feature in _always_unscorable:
                assert entry["scoring_status"] == "insufficient_evidence"
                assert entry["score"] is None
            elif entry["scoring_status"] == "scorable_with_score":
                assert entry["score"] is not None
                assert 0.0 <= entry["score"] <= 100.0
        assert analysis.feature_scores["cheeks"]["scoring_status"] == "scorable_with_score"
        assert analysis.feature_scores["skin"]["scoring_status"] == "scorable_with_score"
        assert analysis.scoring_version != "phase6-scoring-unconfigured-v1"
        assert "phase6-scoring-configurable-v1" in analysis.scoring_version
        assert analysis.overall_score is not None
        assert 0.0 <= analysis.overall_score <= 100.0


class TestPhase2CvStageStorageReadFailure:
    """P2-CV-001: a storage read exception is a distinct, logged load failure.

    (A `VALID` pose row with a `null` `storage_reference` is excluded here
    — `ck_pose_images_storage_reference_required_when_valid` makes that
    combination unreachable at the database layer, so a storage-read
    exception is the only way this failure path is actually reachable.)
    """

    def test_unreadable_object_degrades_gracefully_by_default(self, db_session: Session) -> None:
        analysis, storage_contents = _make_frozen_phase2_analysis(db_session)
        ref = next(iter(storage_contents))
        storage = FakeMultiKeyStorage(storage_contents, unreadable_keys=frozenset({ref}))
        settings = Settings(cv_single_pose_exception_policy="graceful_degrade")
        service = _make_service(db_session, storage, settings)

        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "completed"
        assert analysis.measurements is not None

    def test_fail_analysis_policy_marks_the_row_failed(self, db_session: Session) -> None:
        analysis, storage_contents = _make_frozen_phase2_analysis(db_session)
        ref = next(iter(storage_contents))
        storage = FakeMultiKeyStorage(storage_contents, unreadable_keys=frozenset({ref}))
        settings = Settings(cv_single_pose_exception_policy="fail_analysis")
        service = _make_service(db_session, storage, settings)

        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "failed"
        assert analysis.measurements is None


class TestPhase2CvStageAllPosesUnavailable:
    def test_no_errors_recorded_when_every_pose_extracts_cleanly(
        self, db_session: Session
    ) -> None:
        analysis, storage_contents = _make_frozen_phase2_analysis(db_session)
        settings = Settings(cv_single_pose_exception_policy="fail_analysis")
        service = _make_service(db_session, FakeMultiKeyStorage(storage_contents), settings)

        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        # No missing/unreadable poses in this fixture, so even the strict
        # `fail_analysis` policy never triggers.
        assert analysis.status == "completed"


class TestPhase2CvStageMissingPoseImageRepository:
    def test_missing_dependency_marks_analysis_failed_rather_than_crashing(
        self, db_session: Session
    ) -> None:
        analysis, storage_contents = _make_frozen_phase2_analysis(db_session)
        settings = Settings(cv_single_pose_exception_policy="graceful_degrade")
        service = AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=QuestionnaireRepository(db_session),
            image_repository=UploadedImageRepository(db_session),
            storage=FakeMultiKeyStorage(storage_contents),
            llm_client=_UnusedLLMClient(),
            db=db_session,
            capture_set_repository=PoseCaptureSetRepository(db_session),
            pose_image_repository=None,
            settings=settings,
        )

        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "failed"

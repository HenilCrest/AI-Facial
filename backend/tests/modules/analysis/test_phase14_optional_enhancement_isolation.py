"""P2-ERR-004 (Phase 14): derived-asset + Before/After failure isolation, jointly.

`PHASE2_ARCHITECTURE.md` §21's core rule: derived-evidence generation and
Before/After generation are both **optional-enhancement** failures, never
core failures — neither may ever set `facial_analyses.status = 'failed'`.
P2-DERIV and P2-BA each already have individual failure-isolation
coverage (`test_derived_asset_generation.py`, `test_before_after_generation
.py::test_stub_provider_settles_as_failed_with_no_analysis_impact`);
P2-ERR-004 is the "run both failure modes against the same analysis"
regression pass its own Testing Notes call for.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

import app.modules.analysis.before_after_generation as before_after_generation
from app.core.config import Settings
from app.core.storage.base import StorageBackend, StorageError
from app.db.models.analysis_derived_asset import AnalysisDerivedAsset
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.before_after_generation import generate_before_after_for_analysis
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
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


class ReadOkSaveFailsStorage(StorageBackend):
    """Pose originals load fine (CV needs them); every write fails — the
    derived-asset pipeline's only interaction with storage is `save`."""

    def __init__(self, contents: dict[str, bytes]) -> None:
        self._contents = contents

    def save(self, key: str, data: bytes) -> str:
        raise StorageError("simulated storage outage on write")

    def read(self, storage_reference: str) -> bytes:
        return self._contents[storage_reference]

    def get_url(self, storage_reference: str) -> str:
        raise NotImplementedError

    def delete(self, storage_reference: str) -> None:
        raise NotImplementedError

    def exists(self, storage_reference: str) -> bool:
        return storage_reference in self._contents


class _SharedTestSession:
    """Mirrors `test_before_after_generation.py`'s helper — makes
    `before_after_generation`'s own `SessionLocal()` calls transparent
    wrappers around this file's fixture-managed transaction."""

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


@pytest.fixture(autouse=True)
def _patch_before_after_session(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        before_after_generation, "SessionLocal", lambda: _SharedTestSession(db_session)
    )


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url="unused",
        session_secret="unused",
        local_storage_root=str(tmp_path),
        r2_account_id=None,
        r2_access_key_id=None,
        r2_secret_access_key=None,
        r2_images_bucket_name=None,
        cv_single_pose_exception_policy="graceful_degrade",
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


class TestP2Err004JointOptionalEnhancementFailureIsolation:
    def test_derived_asset_and_before_after_failures_never_fail_the_analysis(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, storage_contents = _make_frozen_phase2_analysis(db_session)
        storage = ReadOkSaveFailsStorage(storage_contents)
        settings = _settings(tmp_path)
        service = AnalysisService(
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

        # 1. Run the real Phase 2 orchestrator with a storage backend that
        #    fails every write — every one of the 22 derived-evidence
        #    assets (11 features x crop/annotation) fails to persist.
        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "completed"
        assert analysis.measurements is not None
        assert analysis.feature_scores is not None

        derived_assets = (
            db_session.query(AnalysisDerivedAsset)
            .filter(AnalysisDerivedAsset.facial_analysis_id == analysis.id)
            .all()
        )
        assert len(derived_assets) == 22
        assert all(asset.status == "failed" for asset in derived_assets)

        # 2. Advance the row to `completed` with an eligible recommendation
        #    (simulating the point once the LLM narrative stage exists,
        #    per `service.py`'s own "Phase 7+ doesn't exist yet" note) and
        #    run Before/After generation — BLK-07's stub provider always
        #    fails, so this is the second optional-enhancement failure
        #    mode against the *same* analysis.
        analysis.status = "completed"
        analysis.analysis_content = {"hair": {"recommendations": ["Try a shorter, textured cut."]}}
        db_session.flush()

        generate_before_after_for_analysis(analysis.id, settings)

        db_session.refresh(analysis)
        latest_before_after = BeforeAfterAssetRepository(db_session).list_latest_by_analysis(
            analysis.id
        )
        assert latest_before_after["hair"].status == "failed"

        # Neither optional-enhancement failure ever touched the core
        # analysis outcome or the CV/scoring output already committed.
        assert analysis.status == "completed"
        assert analysis.measurements is not None
        assert analysis.feature_scores is not None
        assert analysis.analysis_content is not None
        still_failed_derived_assets = (
            db_session.query(AnalysisDerivedAsset)
            .filter(AnalysisDerivedAsset.facial_analysis_id == analysis.id)
            .all()
        )
        assert len(still_failed_derived_assets) == 22
        assert all(asset.status == "failed" for asset in still_failed_derived_assets)

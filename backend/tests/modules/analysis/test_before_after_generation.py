"""Tests for the Before/After generation orchestration (P2-BA-002/003/004/005/009).

`SessionLocal` is monkeypatched to the transactional `db_session` fixture
(mirroring `tests/modules/report/test_report_router.py::_SharedTestSession`)
since `generate_before_after_for_analysis`/`run_attempt` intentionally open
their own session — a real second `SessionLocal()` would be invisible to
this file's fixture-managed transaction.
"""

import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

import app.modules.analysis.before_after_generation as before_after_generation
from app.core.config import Settings
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.before_after_generation import (
    generate_before_after_for_analysis,
    run_attempt,
)
from app.modules.analysis.before_after_provider import (
    BeforeAfterGenerationOutcome,
    BeforeAfterGenerationRequest,
)
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository


class _SharedTestSession:
    """See module docstring — wraps `db_session` so the module's own
    `SessionLocal()`/`close()`/`commit()`/`rollback()` calls don't tear
    down this file's fixture-managed transaction."""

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


class _AlwaysSucceedsProvider:
    def generate(self, request: BeforeAfterGenerationRequest) -> BeforeAfterGenerationOutcome:
        return BeforeAfterGenerationOutcome(
            success=True,
            image_bytes=b"generated-png-bytes",
            provider="fake",
            provider_model_version="v1",
            generation_params={"feature": request.feature},
        )


@pytest.fixture(autouse=True)
def _patch_session(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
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
    )


def _make_phase2_analysis(
    db_session: Session, tmp_path: Path, *, analysis_content: dict | None = None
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
        analysis_content=analysis_content
        or {"hair": {"recommendations": ["Try a shorter, textured cut."]}},
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis, pose_image


class TestGenerateBeforeAfterForAnalysis:
    def test_no_op_for_nonexistent_analysis(self, db_session: Session, tmp_path: Path) -> None:
        generate_before_after_for_analysis(uuid.uuid4(), _settings(tmp_path))  # must not raise

    def test_no_op_for_legacy_analysis(self, db_session: Session, tmp_path: Path) -> None:
        from app.db.models.uploaded_image import UploadedImage

        user = User()
        db_session.add(user)
        db_session.flush()
        response = QuestionnaireResponse(user_id=user.id, responses={"q_gender": "Female"})
        image = UploadedImage(
            user_id=user.id,
            storage_reference="images/x.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1,
            validation_status="valid",
        )
        db_session.add_all([response, image])
        db_session.flush()
        analysis = FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=response.id,
            uploaded_image_id=image.id,
            schema_version="1.0",
            status="completed",
            analysis_content={"hair": {"recommendations": ["x"]}},
        )
        db_session.add(analysis)
        db_session.flush()

        generate_before_after_for_analysis(analysis.id, _settings(tmp_path))

        assert BeforeAfterAssetRepository(db_session).list_latest_by_analysis(analysis.id) == {}

    def test_no_op_when_no_eligible_features(self, db_session: Session, tmp_path: Path) -> None:
        analysis, _pose = _make_phase2_analysis(
            db_session, tmp_path, analysis_content={"eyes": {"recommendations": ["Sleep more."]}}
        )

        generate_before_after_for_analysis(analysis.id, _settings(tmp_path))

        assert BeforeAfterAssetRepository(db_session).list_latest_by_analysis(analysis.id) == {}

    def test_creates_and_settles_a_row_per_eligible_feature(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, _pose = _make_phase2_analysis(db_session, tmp_path)

        generate_before_after_for_analysis(analysis.id, _settings(tmp_path))

        latest = BeforeAfterAssetRepository(db_session).list_latest_by_analysis(analysis.id)
        assert set(latest) == {"hair"}
        assert latest["hair"].status in ("generated", "failed")
        assert latest["hair"].completed_at is not None

    def test_stub_provider_settles_as_failed_with_no_analysis_impact(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, _pose = _make_phase2_analysis(db_session, tmp_path)

        generate_before_after_for_analysis(analysis.id, _settings(tmp_path))

        latest = BeforeAfterAssetRepository(db_session).list_latest_by_analysis(analysis.id)
        assert latest["hair"].status == "failed"
        # P2-BA-009: failure has zero effect on the base analysis.
        refreshed = db_session.get(FacialAnalysis, analysis.id)
        assert refreshed.status == "completed"
        assert refreshed.analysis_content is not None

    def test_does_not_duplicate_an_already_attempted_feature(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, tmp_path)
        BeforeAfterAssetRepository(db_session).start_attempt(
            analysis.id, analysis.user_id, "hair", pose_image.id
        )
        db_session.flush()

        generate_before_after_for_analysis(analysis.id, _settings(tmp_path))

        latest = BeforeAfterAssetRepository(db_session).list_latest_by_analysis(analysis.id)
        assert len(latest) == 1

    def test_never_modifies_the_original_pose_image(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, tmp_path)
        original_reference = pose_image.storage_reference
        original_bytes = (tmp_path / "poses" / "front.jpg").read_bytes()

        generate_before_after_for_analysis(analysis.id, _settings(tmp_path))

        refreshed_pose = db_session.get(PoseImage, pose_image.id)
        assert refreshed_pose.storage_reference == original_reference
        assert (tmp_path / "poses" / "front.jpg").read_bytes() == original_bytes


class TestRunAttemptSuccessPath:
    def test_successful_generation_writes_to_the_generated_namespace(
        self, db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            before_after_generation,
            "build_before_after_provider",
            lambda settings: _AlwaysSucceedsProvider(),
        )
        analysis, pose_image = _make_phase2_analysis(db_session, tmp_path)
        asset = BeforeAfterAssetRepository(db_session).start_attempt(
            analysis.id, analysis.user_id, "hair", pose_image.id
        )
        db_session.flush()

        run_attempt(asset.id, _settings(tmp_path))

        refreshed = BeforeAfterAssetRepository(db_session).get_by_id(asset.id)
        assert refreshed.status == "generated"
        assert refreshed.generated_storage_reference is not None
        assert refreshed.generated_storage_reference.startswith("generated/")
        assert refreshed.provider == "fake"
        assert refreshed.completed_at is not None


class TestRunAttemptNoOps:
    def test_missing_asset_is_a_noop(self, db_session: Session, tmp_path: Path) -> None:
        run_attempt(uuid.uuid4(), _settings(tmp_path))  # must not raise

    def test_non_generating_asset_is_a_noop(self, db_session: Session, tmp_path: Path) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session, tmp_path)
        asset = BeforeAfterAssetRepository(db_session).start_attempt(
            analysis.id, analysis.user_id, "hair", pose_image.id
        )
        BeforeAfterAssetRepository(db_session).mark_failed(asset, failure_reason="already settled")
        db_session.flush()

        run_attempt(asset.id, _settings(tmp_path))  # must not re-run or raise

        refreshed = BeforeAfterAssetRepository(db_session).get_by_id(asset.id)
        assert refreshed.failure_reason == "already settled"

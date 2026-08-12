"""Tests for the Phase 9 orchestration pass (P2-DERIV-001..004,
`generate_and_persist_derived_assets`).
"""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.report_features import REPORT_FEATURES
from app.core.storage.base import StorageBackend, StorageError
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import POSE_TYPES, PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.derived_asset_generation import generate_and_persist_derived_assets
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.derived_asset_storage import DerivedAssetStorage
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes


class _FakeBackend(StorageBackend):
    def __init__(self, fail_keys_containing: str | None = None) -> None:
        self.saved: dict[str, bytes] = {}
        self._fail_keys_containing = fail_keys_containing

    def save(self, key: str, data: bytes) -> str:
        if self._fail_keys_containing and self._fail_keys_containing in key:
            raise StorageError("simulated write failure")
        self.saved[key] = data
        return key

    def read(self, storage_reference: str) -> bytes:
        return self.saved[storage_reference]

    def get_url(self, storage_reference: str) -> str:
        return f"https://signed.example/{storage_reference}"

    def delete(self, storage_reference: str) -> None:
        self.saved.pop(storage_reference, None)

    def exists(self, storage_reference: str) -> bool:
        return storage_reference in self.saved


def _make_phase2_analysis_with_all_poses(
    db_session: Session,
) -> tuple[FacialAnalysis, list[PoseImage]]:
    user = User()
    db_session.add(user)
    db_session.flush()

    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add_all([response, capture_set])
    db_session.flush()

    pose_images = []
    for pose_type in POSE_TYPES:
        pose_image = PoseImage(
            pose_capture_set_id=capture_set.id,
            pose_type=pose_type,
            capture_source="upload",
            status="VALID",
            storage_reference=f"poses/{pose_type}.jpg",
        )
        db_session.add(pose_image)
        pose_images.append(pose_image)
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="phase2-v1",
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis, pose_images


class TestGenerateAndPersistDerivedAssets:
    def test_writes_22_rows_all_generated_when_every_pose_is_available(
        self, db_session: Session
    ) -> None:
        analysis, pose_images = _make_phase2_analysis_with_all_poses(db_session)
        pose_bytes = {
            "FRONT_FACE": make_synthetic_face_bytes(),
            "LEFT_PROFILE": make_synthetic_face_bytes(),
        }
        storage = DerivedAssetStorage(_FakeBackend())
        repository = AnalysisDerivedAssetRepository(db_session)

        generate_and_persist_derived_assets(analysis, pose_images, pose_bytes, storage, repository)

        rows = repository.list_generated_by_analysis(analysis.id)
        assert len(rows) == 2 * len(REPORT_FEATURES)
        assert {r.feature for r in rows} == set(REPORT_FEATURES)
        assert {r.asset_type for r in rows} == {"crop", "annotation"}
        assert all(r.storage_reference is not None for r in rows)
        assert all(r.source_pose_image_id is not None for r in rows)

    def test_missing_pose_bytes_produce_failed_rows_not_a_crash(self, db_session: Session) -> None:
        analysis, pose_images = _make_phase2_analysis_with_all_poses(db_session)
        storage = DerivedAssetStorage(_FakeBackend())
        repository = AnalysisDerivedAssetRepository(db_session)

        generate_and_persist_derived_assets(analysis, pose_images, {}, storage, repository)

        generated = repository.list_generated_by_analysis(analysis.id)
        assert generated == []

    def test_storage_write_failure_for_one_asset_does_not_block_the_rest(
        self, db_session: Session
    ) -> None:
        analysis, pose_images = _make_phase2_analysis_with_all_poses(db_session)
        pose_bytes = {
            "FRONT_FACE": make_synthetic_face_bytes(),
            "LEFT_PROFILE": make_synthetic_face_bytes(),
        }
        # Every `eyes` write fails; every other feature still succeeds.
        storage = DerivedAssetStorage(_FakeBackend(fail_keys_containing="/eyes/"))
        repository = AnalysisDerivedAssetRepository(db_session)

        generate_and_persist_derived_assets(analysis, pose_images, pose_bytes, storage, repository)

        generated = repository.list_generated_by_analysis(analysis.id)
        assert "eyes" not in {r.feature for r in generated}
        assert "jaw" in {r.feature for r in generated}
        assert len(generated) == 2 * (len(REPORT_FEATURES) - 1)

    def test_source_pose_image_id_matches_the_feature_primary_routed_pose(
        self, db_session: Session
    ) -> None:
        analysis, pose_images = _make_phase2_analysis_with_all_poses(db_session)
        pose_bytes = {
            "FRONT_FACE": make_synthetic_face_bytes(),
            "LEFT_PROFILE": make_synthetic_face_bytes(),
        }
        storage = DerivedAssetStorage(_FakeBackend())
        repository = AnalysisDerivedAssetRepository(db_session)
        front_face_id = next(p.id for p in pose_images if p.pose_type == "FRONT_FACE")
        left_profile_id = next(p.id for p in pose_images if p.pose_type == "LEFT_PROFILE")

        generate_and_persist_derived_assets(analysis, pose_images, pose_bytes, storage, repository)

        rows = repository.list_generated_by_analysis(analysis.id)
        eyes_row = next(r for r in rows if r.feature == "eyes" and r.asset_type == "crop")
        ears_row = next(r for r in rows if r.feature == "ears" and r.asset_type == "crop")
        assert eyes_row.source_pose_image_id == front_face_id
        assert ears_row.source_pose_image_id == left_profile_id

"""P2-SEC-004 (Phase 15): per-pose upload validation at 7x volume.

`PHASE2_ARCHITECTURE.md` §20: Phase 1's existing file-type/size/basic-content
validation "now runs seven times per analysis instead of once — no change
in kind, an increase in volume." This test drives all seven pose slots for
one capture set through `CaptureService.submit_pose` on real, separate
threads and DB connections (mirrors `tests/modules/capture/test_concurrency.py`'s
pattern for the same reason: the transactional, single-connection
`db_session` fixture cannot exercise real concurrent writes) and confirms
every slot lands correctly, with no cross-contamination between pose types
across those connections.

Each thread also runs `CaptureService.run_validation_pipeline` (the
validate-before-upload step — nothing is written to storage by
`submit_pose` alone) so the storage-key cross-contamination check below
still has something to inspect.

2026-08-11: poses must now be captured in a fixed order (client direction —
see `docs/superpowers/specs/2026-08-11-pose-capture-order-design.md`),
overriding the previously-confirmed "any order" requirement this test
originally exercised via a `threading.Barrier` forcing all seven
submissions to land at the exact same instant. That scenario is no longer
valid — six of the seven submissions would correctly be rejected as
out-of-order. Threads here still start together and run on independent
connections (retaining the multi-connection/no-cross-contamination
coverage this test exists for), but each pose's thread now waits for the
previous pose in sequence to reach `VALID` before submitting, mirroring
what a real client does under the new rule.
"""

import threading
import uuid
from unittest.mock import patch

from sqlalchemy.orm import sessionmaker

from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import POSE_TYPES, PoseImage
from app.db.models.user import User
from app.db.session import engine
from app.modules.capture.pose_validation import PoseValidationConfig
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.capture.service import CaptureService
from app.modules.capture.storage import PoseImageStorage
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

_PERMISSIVE_CONFIG = PoseValidationConfig(
    sharpness_min_variance=30.0,
    lighting_min_mean_luma=40.0,
    lighting_max_mean_luma=215.0,
    lighting_max_side_luma_ratio=2.2,
    min_face_height_frac=0.12,
    max_face_height_frac=0.92,
    min_face_width_frac=0.10,
    max_face_width_frac=0.95,
    min_eye_span_frac=0.015,
    frontal_max_yaw_offset=0.15,
    angle45_min_yaw_offset=0.08,
    angle45_max_yaw_offset=0.50,
    profile_min_yaw_offset=0.20,
    duplicate_hash_max_distance=8,
    identity_max_ratio_deviation=0.12,
)


def test_seven_concurrent_pose_submissions_are_all_recorded_correctly(tmp_path) -> None:
    SessionLocal = sessionmaker(bind=engine)
    setup_session = SessionLocal()
    user_id: uuid.UUID
    capture_set_id: uuid.UUID
    try:
        user = User()
        setup_session.add(user)
        setup_session.flush()
        capture_set = PoseCaptureSet(user_id=user.id)
        setup_session.add(capture_set)
        setup_session.flush()
        setup_session.commit()
        user_id = user.id
        capture_set_id = capture_set.id

        storage_backend = LocalFilesystemStorage(tmp_path)
        # One event per pose_type, set once that pose's thread has finished
        # (successfully or not) — the next pose's thread waits on the
        # previous one before submitting, per the fixed capture order.
        ready_events = {pose_type: threading.Event() for pose_type in POSE_TYPES}
        results: dict[str, object] = {}
        errors: list[BaseException] = []
        lock = threading.Lock()

        def submit_one(pose_type: str) -> None:
            session = SessionLocal()
            try:
                index = POSE_TYPES.index(pose_type)
                if index > 0:
                    ready_events[POSE_TYPES[index - 1]].wait(timeout=10)
                service = CaptureService(
                    session,
                    PoseCaptureSetRepository(session),
                    PoseImageRepository(session),
                    PoseImageStorage(storage_backend),
                )
                # A genuine, distinct-per-pose synthetic face — needs to pass
                # real CV validation (face detection etc.) so the upload this
                # test inspects actually happens; the marker keeps the seven
                # images from being byte-identical (which would otherwise
                # trip the cross-slot duplicate_photo check against itself).
                image_bytes = make_synthetic_face_bytes(marker_index=index)
                result = service.submit_pose(
                    user_id, capture_set_id, pose_type, "upload", image_bytes, "image/jpeg"
                )
                with lock:
                    results[pose_type] = result
                service.run_validation_pipeline(
                    result.pose_image_id,
                    user_id,
                    result.clean_bytes,
                    result.mime_type,
                    _PERMISSIVE_CONFIG,
                )
            except BaseException as exc:  # noqa: BLE001 — surfaced via `errors` below
                with lock:
                    errors.append(exc)
            finally:
                ready_events[pose_type].set()
                session.close()

        # Pose-angle correctness isn't what this test is about (each thread
        # submits the same frontal synthetic face regardless of pose_type,
        # same simplification `tests/integration/conftest.py`'s E2E fixture
        # uses) — stubbed out so every slot reaches VALID and this test can
        # inspect the resulting storage key.
        with patch(
            "app.modules.capture.pose_validation._check_pose_specific_regions",
            return_value={"passed": True, "detail": "stubbed for concurrency volume test"},
        ):
            threads = [
                threading.Thread(target=submit_one, args=(pose_type,)) for pose_type in POSE_TYPES
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=10)

        assert not errors, f"unexpected errors during concurrent pose submission: {errors}"
        assert set(results.keys()) == set(POSE_TYPES)
        for pose_type, result in results.items():
            assert result.status == "VALIDATING"
            assert result.pose_type == pose_type

        verify_session = SessionLocal()
        try:
            rows = (
                verify_session.query(PoseImage)
                .filter(PoseImage.pose_capture_set_id == capture_set_id)
                .all()
            )
            assert len(rows) == len(POSE_TYPES), "exactly one row per pose type, no duplicates/loss"
            by_pose_type = {row.pose_type: row for row in rows}
            assert set(by_pose_type.keys()) == set(POSE_TYPES)
            for pose_type, row in by_pose_type.items():
                assert row.status == "VALID", (
                    f"{pose_type} unexpectedly failed validation: {row.rejection_reason}"
                )
                # `build_pose_image_key` embeds the pose type in the storage
                # key (`poses/{user}/{capture_set}/{pose_type}/...`) — this
                # is the concrete check that no slot's write landed under a
                # different pose type's key under concurrent load.
                assert row.storage_reference is not None
                assert f"/{pose_type}/" in row.storage_reference
        finally:
            verify_session.close()
    finally:
        # Explicit cleanup — this test commits real rows outside the
        # rollback-per-test `db_session` fixture, since genuine concurrent
        # writes require separate, independently-committing connections
        # (same rationale as `test_concurrency.py::test_concurrent_freeze_only_one_succeeds`).
        cleanup_session = SessionLocal()
        try:
            cleanup_session.query(PoseImage).filter(
                PoseImage.pose_capture_set_id == capture_set_id
            ).delete()
            cleanup_session.query(PoseCaptureSet).filter(
                PoseCaptureSet.id == capture_set_id
            ).delete()
            cleanup_session.query(User).filter(User.id == user_id).delete()
            cleanup_session.commit()
        finally:
            cleanup_session.close()
        setup_session.close()

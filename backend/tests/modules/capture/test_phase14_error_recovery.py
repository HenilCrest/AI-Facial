"""Phase 14 (Error / Failure / Recovery) tests for the capture module.

P2-ERR-001 — upload/validation failure isolation: a rejected/failed pose
slot must never affect the other six slots (`PHASE2_ARCHITECTURE.md` §21
"Individual pose upload failure"/"Pose validation failure" rows).

P2-ERR-002 — capture resume failure handling: a resumed capture must
reconstruct the exact same N/7 state it had before an interruption
(`PHASE2_PRD.md` §21.8). `CaptureService.build_progress_view` already
derives progress live from `pose_images` rows on every call rather than a
stored counter (`service.py` docstring), so "resume" is exercised here by
building a *new* `CaptureService` (a fresh request/session) against a
capture set left mid-flight by an earlier one, mirroring what actually
happens across two separate HTTP requests.
"""

from pathlib import Path

from sqlalchemy.orm import Session

from app.core.exceptions import ValidationError
from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.user import User
from app.modules.capture.pose_validation import PoseValidationConfig
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.capture.service import CaptureService
from app.modules.capture.storage import PoseImageStorage
from tests.modules.analysis.cv.conftest import make_blank_image_bytes
from tests.modules.upload.conftest import make_image_bytes

_VALIDATION_CONFIG = PoseValidationConfig(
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

_OTHER_SIX_POSES = (
    "LEFT_PROFILE",
    "RIGHT_PROFILE",
    "LEFT_45",
    "RIGHT_45",
    "SMILE",
    "TOP_OF_HEAD",
)


def _make_service(db_session: Session, tmp_path: Path) -> CaptureService:
    backend = LocalFilesystemStorage(tmp_path)
    return CaptureService(
        db_session,
        PoseCaptureSetRepository(db_session),
        PoseImageRepository(db_session),
        PoseImageStorage(backend),
    )


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


def _submit_and_validate(
    service: CaptureService,
    user_id,
    capture_set_id,
    pose_type: str,
    image_bytes: bytes,
) -> None:
    """Submit a pose then immediately run the (synchronous, in-test) validation pipeline.

    Only used for the one pose under test in each scenario below — see
    `_force_valid_slots` for why the other six use a direct repository
    write instead of a real MediaPipe pass.
    """
    result = service.submit_pose(
        user_id, capture_set_id, pose_type, "upload", image_bytes, "image/jpeg"
    )
    service.run_validation_pipeline(
        result.pose_image_id, user_id, result.clean_bytes, result.mime_type, _VALIDATION_CONFIG
    )


def _force_valid_slots(db_session: Session, capture_set_id, pose_types) -> None:
    """Directly create+validate slots for `pose_types`, bypassing real pose-correctness detection.

    `make_synthetic_face_bytes()` draws a single frontal-facing face — real
    enough for MediaPipe to detect exactly one face (used for `FRONT_FACE`
    cases below), but not posed correctly for `LEFT_PROFILE`/`RIGHT_45`/etc,
    which would fail `run_pose_validation_pipeline`'s yaw checks for reasons
    unrelated to what these isolation/resume tests are about (pose-angle
    correctness is already covered by `test_pose_validation.py`). Mirrors
    the same "force `VALID` directly" pattern
    `tests/modules/analysis/test_analysis_service_phase2.py::_make_ready_capture_set`
    already uses.
    """
    image_repo = PoseImageRepository(db_session)
    for pose_type in pose_types:
        slot = image_repo.create_slot(
            capture_set_id,
            pose_type,
            storage_reference=f"poses/{capture_set_id}/{pose_type}.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALID"
    db_session.flush()


class TestP2Err001UploadValidationFailureIsolation:
    """A rejected pose slot never affects the other six (`PHASE2_ARCHITECTURE.md` §21)."""

    def test_one_pose_failing_async_validation_leaves_other_six_valid(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        _force_valid_slots(db_session, capture_set.id, _OTHER_SIX_POSES)
        # FRONT_FACE deliberately fails (blank image -> no face detected).
        _submit_and_validate(
            service, user.id, capture_set.id, "FRONT_FACE", make_blank_image_bytes(300)
        )

        view = service.build_progress_view(capture_set)

        assert view.poses["FRONT_FACE"].status == "REJECTED"
        assert view.poses["FRONT_FACE"].rejection_reason is not None
        for pose_type in _OTHER_SIX_POSES:
            assert view.poses[pose_type].status == "VALID"
            assert view.poses[pose_type].rejection_reason is None
        assert view.poses_completed == 6
        assert view.can_start_analysis is False

    def test_one_pose_failing_upload_validation_leaves_other_six_untouched(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        _force_valid_slots(db_session, capture_set.id, _OTHER_SIX_POSES)
        before = service.build_progress_view(capture_set)

        # Empty bytes fail Phase 1's shared `validate_upload` before a
        # `pose_images` row is even created for this slot — the earliest
        # possible failure point in the submission path.
        try:
            service.submit_pose(user.id, capture_set.id, "FRONT_FACE", "upload", b"", "image/jpeg")
            raise AssertionError("expected ValidationError")
        except ValidationError:
            pass

        after = service.build_progress_view(capture_set)

        assert after.poses["FRONT_FACE"].status == "PENDING"
        for pose_type in _OTHER_SIX_POSES:
            assert after.poses[pose_type].status == before.poses[pose_type].status == "VALID"
        assert after.poses_completed == before.poses_completed == 6

    def test_replacing_one_slot_never_touches_a_sibling_mid_validation(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        """Concurrency-adjacent isolation check: siblings unaffected even
        while one slot is transiently `VALIDATING` (P2-ERR-001 combined
        with the CAS guards `pose_mutation_guard.py` already provides)."""
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        _force_valid_slots(db_session, capture_set.id, _OTHER_SIX_POSES)
        # FRONT_FACE submitted but not yet validated -> still VALIDATING.
        service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_image_bytes(400, 400, "JPEG"),
            "image/jpeg",
        )

        view = service.build_progress_view(capture_set)

        assert view.poses["FRONT_FACE"].status == "VALIDATING"
        for pose_type in _OTHER_SIX_POSES:
            assert view.poses[pose_type].status == "VALID"
        assert view.poses_completed == 6


class TestP2Err002CaptureResumeFailureHandling:
    """A resumed capture reconstructs the exact same N/7 state (`PHASE2_PRD.md` §21.8)."""

    def test_resume_after_interruption_reports_identical_progress(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        first_request_service = _make_service(db_session, tmp_path)
        capture_set, _ = first_request_service.create_or_resume_capture_set(user.id)

        completed_poses = ("FRONT_FACE", "LEFT_PROFILE", "LEFT_45", "SMILE")
        _force_valid_slots(db_session, capture_set.id, completed_poses)
        progress_before_interruption = first_request_service.build_progress_view(capture_set)

        # Simulate the session ending here (browser closed, network drop)
        # and a brand new request/service instance picking the flow back up.
        second_request_service = _make_service(db_session, tmp_path)
        resumed_capture_set = second_request_service.get_active_capture_set(user.id)
        assert resumed_capture_set is not None
        assert resumed_capture_set.id == capture_set.id

        progress_after_resume = second_request_service.build_progress_view(resumed_capture_set)

        assert progress_after_resume.poses_completed == 4
        assert progress_before_interruption.poses_completed == 4
        assert progress_after_resume.can_start_analysis is False
        for pose_type in completed_poses:
            assert progress_after_resume.poses[pose_type].status == "VALID"
        for pose_type in ("RIGHT_PROFILE", "RIGHT_45", "TOP_OF_HEAD"):
            assert progress_after_resume.poses[pose_type].status == "PENDING"

    def test_resume_preserves_a_slot_still_mid_validation_at_interruption(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        """A slot interrupted between `submit_pose` and validation completing
        (e.g. worker crash) resumes exactly where it was — `VALIDATING`, not
        silently dropped back to `PENDING` or promoted to `VALID`."""
        user = _make_user(db_session)
        first_request_service = _make_service(db_session, tmp_path)
        capture_set, _ = first_request_service.create_or_resume_capture_set(user.id)

        _force_valid_slots(db_session, capture_set.id, ("FRONT_FACE", "LEFT_PROFILE"))
        # RIGHT_PROFILE submitted, validation pipeline never runs (crash).
        first_request_service.submit_pose(
            user.id,
            capture_set.id,
            "RIGHT_PROFILE",
            "upload",
            make_image_bytes(400, 400, "JPEG"),
            "image/jpeg",
        )

        second_request_service = _make_service(db_session, tmp_path)
        resumed_capture_set = second_request_service.get_active_capture_set(user.id)
        assert resumed_capture_set is not None
        progress = second_request_service.build_progress_view(resumed_capture_set)

        assert progress.poses["FRONT_FACE"].status == "VALID"
        assert progress.poses["LEFT_PROFILE"].status == "VALID"
        assert progress.poses["RIGHT_PROFILE"].status == "VALIDATING"
        assert progress.poses_completed == 2
        for pose_type in ("LEFT_45", "RIGHT_45", "SMILE", "TOP_OF_HEAD"):
            assert progress.poses[pose_type].status == "PENDING"

    def test_resume_with_no_capture_set_yet_reports_none(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        """A user who never started a capture has nothing to resume — the
        resume endpoint's `None` case, not an error."""
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)

        assert service.get_active_capture_set(user.id) is None

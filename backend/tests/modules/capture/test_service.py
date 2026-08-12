"""Tests for `CaptureService` — the business logic behind P2-API-001–006."""

import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.user import User
from app.modules.capture.pose_validation import PoseValidationConfig
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.capture.service import CaptureService
from app.modules.capture.storage import PoseImageStorage
from tests.modules.analysis.cv.conftest import make_blank_image_bytes, make_synthetic_face_bytes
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


class TestCreateOrResumeCaptureSet:
    def test_first_call_creates_a_new_set(self, db_session: Session, tmp_path: Path) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)

        capture_set, created = service.create_or_resume_capture_set(user.id)

        assert created is True
        assert capture_set.status == "in_progress"

    def test_second_call_returns_the_same_set(self, db_session: Session, tmp_path: Path) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        first, _ = service.create_or_resume_capture_set(user.id)

        second, created = service.create_or_resume_capture_set(user.id)

        assert created is False
        assert second.id == first.id


class TestGetOwnedCaptureSet:
    def test_missing_raises_not_found(self, db_session: Session, tmp_path: Path) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)

        with pytest.raises(NotFoundError):
            service.get_owned_capture_set(user.id, uuid.uuid4())

    def test_non_owner_raises_forbidden(self, db_session: Session, tmp_path: Path) -> None:
        owner = _make_user(db_session)
        other = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(owner.id)

        with pytest.raises(ForbiddenError):
            service.get_owned_capture_set(other.id, capture_set.id)


class TestBuildProgressView:
    def test_untouched_set_reports_all_seven_pending(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        view = service.build_progress_view(capture_set)

        assert view.poses_total == 7
        assert view.poses_completed == 0
        assert view.can_start_analysis is False
        assert len(view.poses) == 7
        assert all(slot.status == "PENDING" for slot in view.poses.values())

    def test_valid_slots_count_toward_progress(self, db_session: Session, tmp_path: Path) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        slot = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/x.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALID"
        db_session.flush()

        view = service.build_progress_view(capture_set)

        assert view.poses_completed == 1
        assert view.poses["FRONT_FACE"].status == "VALID"
        assert view.can_start_analysis is False


class TestSubmitPose:
    def test_first_submission_transitions_to_validating(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        result = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_image_bytes(400, 400, "JPEG"),
            "image/jpeg",
        )

        assert result.status == "VALIDATING"
        assert result.pose_type == "FRONT_FACE"
        assert result.capture_source == "upload"

    def test_invalid_pose_type_raises_validation_error(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        with pytest.raises(ValidationError) as exc_info:
            service.submit_pose(
                user.id,
                capture_set.id,
                "NOT_A_REAL_POSE",
                "upload",
                make_image_bytes(400, 400, "JPEG"),
                "image/jpeg",
            )
        assert exc_info.value.errors[0]["code"] == "INVALID_POSE_TYPE"

    def test_submission_against_frozen_set_raises_conflict(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        capture_set.status = "frozen"
        capture_set.frozen_at = datetime.now(UTC)
        db_session.flush()

        with pytest.raises(ConflictError) as exc_info:
            service.submit_pose(
                user.id,
                capture_set.id,
                "FRONT_FACE",
                "upload",
                make_image_bytes(400, 400, "JPEG"),
                "image/jpeg",
            )
        assert exc_info.value.errors[0]["code"] == "CAPTURE_SET_FROZEN"

    def test_submission_while_validating_raises_conflict(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/x.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        # already at UPLOADED_CAPTURED after create_slot; force VALIDATING.
        slot = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert slot is not None
        slot.status = "VALIDATING"
        db_session.flush()

        with pytest.raises(ConflictError) as exc_info:
            service.submit_pose(
                user.id,
                capture_set.id,
                "FRONT_FACE",
                "upload",
                make_image_bytes(400, 400, "JPEG"),
                "image/jpeg",
            )
        assert exc_info.value.errors[0]["code"] == "POSE_STILL_VALIDATING"

    def test_replacing_a_rejected_slot_clears_prior_validation(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/x.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert slot is not None
        slot.status = "REJECTED"
        slot.validation_details = {"anything": True}
        slot.rejection_reason = "old reason"
        db_session.flush()

        result = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "camera",
            make_image_bytes(400, 400, "JPEG"),
            "image/jpeg",
        )

        assert result.status == "VALIDATING"
        db_session.refresh(slot)
        assert slot.validation_details is None
        assert slot.capture_source == "camera"

    def test_too_small_image_is_rejected_without_persisting(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        with pytest.raises(ValidationError):
            service.submit_pose(
                user.id,
                capture_set.id,
                "FRONT_FACE",
                "upload",
                make_image_bytes(10, 10, "JPEG"),
                "image/jpeg",
            )

        image_repo = PoseImageRepository(db_session)
        assert image_repo.get_slot(capture_set.id, "FRONT_FACE") is None


class TestPoseOrderEnforcement:
    """2026-08-11 client direction: poses must be captured in `POSE_TYPES`
    order, starting from FRONT_FACE — overrides the previously-confirmed
    "any order" requirement
    (`docs/superpowers/specs/2026-08-11-pose-capture-order-design.md`).
    """

    def test_first_submission_must_be_front_face(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        with pytest.raises(ConflictError) as exc_info:
            service.submit_pose(
                user.id,
                capture_set.id,
                "LEFT_PROFILE",
                "upload",
                make_image_bytes(400, 400, "JPEG"),
                "image/jpeg",
            )
        assert exc_info.value.errors[0]["code"] == "POSE_OUT_OF_ORDER"
        assert "Front Face" in str(exc_info.value)

    def test_submitting_the_next_expected_pose_succeeds(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        front = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/front.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        front.status = "VALID"
        db_session.flush()

        result = service.submit_pose(
            user.id,
            capture_set.id,
            "LEFT_PROFILE",
            "upload",
            make_image_bytes(400, 400, "JPEG"),
            "image/jpeg",
        )

        assert result.status == "VALIDATING"

    def test_skipping_ahead_past_the_next_expected_pose_is_rejected(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        front = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/front.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        front.status = "VALID"
        db_session.flush()

        with pytest.raises(ConflictError) as exc_info:
            service.submit_pose(
                user.id,
                capture_set.id,
                "RIGHT_45",  # skips LEFT_PROFILE and RIGHT_PROFILE
                "upload",
                make_image_bytes(400, 400, "JPEG"),
                "image/jpeg",
            )
        assert exc_info.value.errors[0]["code"] == "POSE_OUT_OF_ORDER"
        assert "Left Profile" in str(exc_info.value)

    def test_retrying_the_next_expected_pose_after_rejection_is_allowed(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        """A REJECTED (not VALID) next-expected slot is still index 0 — its
        own retry is a resubmission of the current step, not a skip-ahead."""
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        front = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference=None,
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        front.status = "REJECTED"
        db_session.flush()

        result = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_image_bytes(400, 400, "JPEG"),
            "image/jpeg",
        )

        assert result.status == "VALIDATING"

    def test_redoing_an_earlier_valid_pose_resets_later_valid_slots(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        front = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/front.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        front.status = "VALID"
        left = image_repo.create_slot(
            capture_set.id,
            "LEFT_PROFILE",
            storage_reference="poses/left.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        left.status = "VALID"
        db_session.flush()

        result = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_image_bytes(400, 400, "JPEG"),
            "image/jpeg",
        )

        assert result.status == "VALIDATING"
        # LEFT_PROFILE was validated against the old FRONT_FACE photo —
        # reset to PENDING (no row) rather than kept stale.
        assert image_repo.get_slot(capture_set.id, "LEFT_PROFILE") is None

    def test_redoing_an_earlier_pose_does_not_touch_earlier_siblings(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        front = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/front.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        front.status = "VALID"
        left = image_repo.create_slot(
            capture_set.id,
            "LEFT_PROFILE",
            storage_reference="poses/left.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        left.status = "VALID"
        right = image_repo.create_slot(
            capture_set.id,
            "RIGHT_PROFILE",
            storage_reference="poses/right.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        right.status = "VALID"
        db_session.flush()

        service.submit_pose(
            user.id,
            capture_set.id,
            "LEFT_PROFILE",
            "upload",
            make_image_bytes(400, 400, "JPEG"),
            "image/jpeg",
        )

        # FRONT_FACE (earlier than the redone pose) is untouched.
        front_after = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert front_after is not None
        assert front_after.status == "VALID"
        # RIGHT_PROFILE (later than the redone pose) is reset.
        assert image_repo.get_slot(capture_set.id, "RIGHT_PROFILE") is None

    def test_redoing_an_earlier_pose_skips_a_later_slot_mid_validation(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        """The cascade reuses the same CAS-guarded delete `remove_pose` does
        — a later slot mid-validation is superseded, never corrupted."""
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        front = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/front.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        front.status = "VALID"
        left = image_repo.create_slot(
            capture_set.id,
            "LEFT_PROFILE",
            storage_reference=None,
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        left.status = "VALIDATING"
        db_session.flush()

        result = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_image_bytes(400, 400, "JPEG"),
            "image/jpeg",
        )

        assert result.status == "VALIDATING"
        still_validating = image_repo.get_slot(capture_set.id, "LEFT_PROFILE")
        assert still_validating is not None
        assert still_validating.status == "VALIDATING"


class TestGetPoseDetail:
    def test_untouched_slot_is_pending_with_no_validation(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        detail = service.get_pose_detail(user.id, capture_set.id, "FRONT_FACE")

        assert detail.status == "PENDING"
        assert detail.validation is None
        assert detail.user_guidance == []

    def test_rejected_slot_surfaces_validation_and_guidance(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        image_repo.create_slot(
            capture_set.id,
            "LEFT_PROFILE",
            storage_reference="poses/x.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="camera",
        )
        slot = image_repo.get_slot(capture_set.id, "LEFT_PROFILE")
        assert slot is not None
        slot.status = "REJECTED"
        slot.rejection_reason = "Image does not clearly show the required profile angle."
        slot.validation_details = {
            "pose_correctness": {"passed": False, "detected_pose": "LEFT_45"},
            "face_detected": True,
            "single_usable_face": True,
            "sharpness": {"passed": True},
            "lighting": {"passed": True},
            "obstruction": {"passed": True},
            "framing": {"passed": True},
            "pose_specific_regions_visible": {"passed": False},
            "duplicate_photo": {"passed": True},
            "face_identity_consistent": {"passed": True},
            "content_hash": "a" * 64,
            "identity_signature": None,
            "overall_usable": False,
            "rejection_reasons": ["pose_mismatch"],
        }
        db_session.flush()

        detail = service.get_pose_detail(user.id, capture_set.id, "LEFT_PROFILE")

        assert detail.status == "REJECTED"
        assert detail.validation is not None
        assert "rejection_reasons" not in detail.validation
        assert len(detail.user_guidance) == 2


class TestRemovePose:
    def test_removing_an_untouched_slot_is_a_no_op_success(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)

        result = service.remove_pose(user.id, capture_set.id, "FRONT_FACE")

        assert result.status == "PENDING"

    def test_removing_a_valid_slot_deletes_the_row(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/x.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert slot is not None
        slot.status = "VALID"
        db_session.flush()

        result = service.remove_pose(user.id, capture_set.id, "FRONT_FACE")

        assert result.status == "PENDING"
        assert image_repo.get_slot(capture_set.id, "FRONT_FACE") is None

    def test_removing_while_validating_raises_conflict(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/x.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert slot is not None
        slot.status = "VALIDATING"
        db_session.flush()

        with pytest.raises(ConflictError) as exc_info:
            service.remove_pose(user.id, capture_set.id, "FRONT_FACE")
        assert exc_info.value.errors[0]["code"] == "POSE_STILL_VALIDATING"

    def test_removing_against_frozen_set_raises_conflict(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        capture_set.status = "frozen"
        capture_set.frozen_at = datetime.now(UTC)
        db_session.flush()

        with pytest.raises(ConflictError) as exc_info:
            service.remove_pose(user.id, capture_set.id, "FRONT_FACE")
        assert exc_info.value.errors[0]["code"] == "CAPTURE_SET_FROZEN"

    def test_removing_an_earlier_valid_pose_resets_later_valid_slots(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        """2026-08-11 client direction: removing an earlier pose invalidates
        later poses' cross-slot face-identity comparisons the same way
        replacing one does — see `TestPoseOrderEnforcement`."""
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        front = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/front.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        front.status = "VALID"
        left = image_repo.create_slot(
            capture_set.id,
            "LEFT_PROFILE",
            storage_reference="poses/left.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        left.status = "VALID"
        db_session.flush()

        result = service.remove_pose(user.id, capture_set.id, "FRONT_FACE")

        assert result.status == "PENDING"
        assert image_repo.get_slot(capture_set.id, "FRONT_FACE") is None
        assert image_repo.get_slot(capture_set.id, "LEFT_PROFILE") is None

    def test_removing_an_earlier_pose_skips_a_later_slot_mid_validation(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        front = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/front.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        front.status = "VALID"
        left = image_repo.create_slot(
            capture_set.id,
            "LEFT_PROFILE",
            storage_reference=None,
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        left.status = "VALIDATING"
        db_session.flush()

        result = service.remove_pose(user.id, capture_set.id, "FRONT_FACE")

        assert result.status == "PENDING"
        still_validating = image_repo.get_slot(capture_set.id, "LEFT_PROFILE")
        assert still_validating is not None
        assert still_validating.status == "VALIDATING"


class TestRunValidationPipeline:
    """Phase 4's async validation pipeline entry point (P2-VAL-002–008)."""

    def test_good_photo_resolves_to_valid(self, db_session: Session, tmp_path: Path) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        submission = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_synthetic_face_bytes(400),
            "image/jpeg",
        )
        image_repo = PoseImageRepository(db_session)
        slot_before = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert slot_before is not None
        # Nothing is uploaded to storage until validation passes.
        assert slot_before.storage_reference is None

        service.run_validation_pipeline(
            submission.pose_image_id,
            user.id,
            submission.clean_bytes,
            submission.mime_type,
            _VALIDATION_CONFIG,
        )

        slot = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert slot is not None
        assert slot.status == "VALID"
        assert slot.validation_details is not None
        assert slot.validation_details["overall_usable"] is True
        assert slot.validation_version == "phase2-validation-v1"
        assert slot.rejection_reason is None
        assert slot.validated_at is not None
        assert slot.storage_reference is not None

    def test_bad_photo_resolves_to_rejected(self, db_session: Session, tmp_path: Path) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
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

        image_repo = PoseImageRepository(db_session)
        slot = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert slot is not None
        assert slot.status == "REJECTED"
        assert slot.validation_details["overall_usable"] is False
        assert "face_detected" in slot.validation_details["rejection_reasons"]
        assert "didn't pass our checks" in (slot.rejection_reason or "").lower()
        # A rejected photo is never uploaded to R2.
        assert slot.storage_reference is None

    def test_no_op_for_unknown_slot(self, db_session: Session, tmp_path: Path) -> None:
        service = _make_service(db_session, tmp_path)

        # Must not raise — there is no request left to receive an exception
        # (mirrors the background-task-invoked contract in router.py).
        service.run_validation_pipeline(
            uuid.uuid4(), uuid.uuid4(), b"", "image/jpeg", _VALIDATION_CONFIG
        )

    def test_no_op_when_slot_already_settled(self, db_session: Session, tmp_path: Path) -> None:
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)
        slot = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/already-settled.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALID"
        db_session.flush()

        service.run_validation_pipeline(slot.id, user.id, b"", "image/jpeg", _VALIDATION_CONFIG)

        db_session.refresh(slot)
        assert slot.status == "VALID"
        assert slot.validation_details is None

    def test_retry_after_rejection_reenters_the_pipeline(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        """P2-VAL-008: a replace after REJECTED is validated independently of the prior attempt."""
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_repo = PoseImageRepository(db_session)

        first = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_blank_image_bytes(300),
            "image/jpeg",
        )
        service.run_validation_pipeline(
            first.pose_image_id, user.id, first.clean_bytes, first.mime_type, _VALIDATION_CONFIG
        )
        slot = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert slot is not None
        assert slot.status == "REJECTED"

        retry = service.submit_pose(
            user.id,
            capture_set.id,
            "FRONT_FACE",
            "upload",
            make_synthetic_face_bytes(400),
            "image/jpeg",
        )
        assert retry.status == "VALIDATING"
        assert retry.pose_image_id == first.pose_image_id  # same slot, replaced in place
        db_session.refresh(slot)
        assert slot.validation_details is None  # cleared by the replace

        service.run_validation_pipeline(
            retry.pose_image_id, user.id, retry.clean_bytes, retry.mime_type, _VALIDATION_CONFIG
        )

        db_session.refresh(slot)
        assert slot.status == "VALID"

    def test_duplicate_photo_across_slots_is_rejected_and_not_uploaded(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        """Cross-slot duplicate check: the same photo can't validate for two poses."""
        user = _make_user(db_session)
        service = _make_service(db_session, tmp_path)
        capture_set, _ = service.create_or_resume_capture_set(user.id)
        image_bytes = make_synthetic_face_bytes(400)

        front = service.submit_pose(
            user.id, capture_set.id, "FRONT_FACE", "upload", image_bytes, "image/jpeg"
        )
        service.run_validation_pipeline(
            front.pose_image_id, user.id, front.clean_bytes, front.mime_type, _VALIDATION_CONFIG
        )
        image_repo = PoseImageRepository(db_session)
        front_slot = image_repo.get_slot(capture_set.id, "FRONT_FACE")
        assert front_slot is not None
        assert front_slot.status == "VALID"

        # LEFT_PROFILE, not SMILE — the cross-slot duplicate check is
        # pose-family-agnostic, and LEFT_PROFILE is the actual
        # next-expected pose after FRONT_FACE under the fixed capture order.
        left_profile = service.submit_pose(
            user.id, capture_set.id, "LEFT_PROFILE", "upload", image_bytes, "image/jpeg"
        )
        service.run_validation_pipeline(
            left_profile.pose_image_id,
            user.id,
            left_profile.clean_bytes,
            left_profile.mime_type,
            _VALIDATION_CONFIG,
        )

        left_profile_slot = image_repo.get_slot(capture_set.id, "LEFT_PROFILE")
        assert left_profile_slot is not None
        assert left_profile_slot.status == "REJECTED"
        assert "duplicate_photo" in left_profile_slot.validation_details["rejection_reasons"]
        assert "didn't pass our checks" in (left_profile_slot.rejection_reason or "").lower()
        assert left_profile_slot.storage_reference is None

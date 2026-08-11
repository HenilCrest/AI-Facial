"""`pose_capture_sets` / `pose_images` repositories (P2-API-001–006).

The only code path that touches these two tables directly
(`PHASE2_DATABASE.md` §2.2–§2.3) — the capture service never issues raw
SQLAlchemy queries against them itself, mirroring the established
`UploadedImageRepository`/`FacialAnalysisRepository` pattern.
"""

import uuid

from sqlalchemy.orm import Session

from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage


class PoseCaptureSetRepository:
    """Data access for the `pose_capture_sets` table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, user_id: uuid.UUID) -> PoseCaptureSet:
        """Persist a new `in_progress` capture set (§4.2)."""
        capture_set = PoseCaptureSet(user_id=user_id)
        self._db.add(capture_set)
        self._db.flush()
        return capture_set

    def get_active_in_progress(self, user_id: uuid.UUID) -> PoseCaptureSet | None:
        """Return `user_id`'s `in_progress` capture set, if any (§4.2/§4.3).

        Application-level enforcement of "at most one `in_progress` set
        per user" only — the most-recent match is returned when the
        invariant is (unexpectedly) violated. The database-level
        constraint closing this race is BLK-03, not adopted here.
        """
        return (
            self._db.query(PoseCaptureSet)
            .filter(PoseCaptureSet.user_id == user_id, PoseCaptureSet.status == "in_progress")
            .order_by(PoseCaptureSet.created_at.desc())
            .first()
        )

    def get_by_id(self, capture_set_id: uuid.UUID) -> PoseCaptureSet | None:
        """Return the capture set with `capture_set_id`, or `None` if it doesn't exist.

        Ownership is not checked here — that is the service layer's
        responsibility, matching the established repository pattern.
        """
        return self._db.get(PoseCaptureSet, capture_set_id)


class PoseImageRepository:
    """Data access for the `pose_images` table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_by_capture_set(self, capture_set_id: uuid.UUID) -> list[PoseImage]:
        """Return every existing slot row for `capture_set_id` (fewer than 7 while in progress)."""
        return (
            self._db.query(PoseImage).filter(PoseImage.pose_capture_set_id == capture_set_id).all()
        )

    def get_by_id(self, pose_image_id: uuid.UUID) -> PoseImage | None:
        """Return the `pose_images` row with `pose_image_id`, or `None` if it doesn't exist.

        Ownership is not checked here — used by Phase 4's background
        validation pipeline (`capture/service.py::run_validation_pipeline`),
        which runs outside any request/user context.
        """
        return self._db.get(PoseImage, pose_image_id)

    def get_slot(self, capture_set_id: uuid.UUID, pose_type: str) -> PoseImage | None:
        """Return the current row for one `(capture_set_id, pose_type)` slot, if it exists."""
        return (
            self._db.query(PoseImage)
            .filter(
                PoseImage.pose_capture_set_id == capture_set_id,
                PoseImage.pose_type == pose_type,
            )
            .one_or_none()
        )

    def create_slot(
        self,
        capture_set_id: uuid.UUID,
        pose_type: str,
        *,
        storage_reference: str | None,
        mime_type: str,
        file_size_bytes: int,
        capture_source: str,
    ) -> PoseImage:
        """Create a slot's first row (no prior submission existed) at `UPLOADED_CAPTURED`.

        Mirrors the state `replace_pose_image_if_not_validating` lands an
        existing row in, so both the create and replace paths converge on
        the same "submitted, awaiting the VALIDATING transition" state
        before the service layer calls `mark_validating`.

        `storage_reference` is `None` until the image passes validation —
        the submission is only uploaded to R2 once `overall_usable` is
        `True` (`capture/service.py::run_validation_pipeline`), so a
        rejected photo never touches storage. This is compatible with the
        `pose_images` schema as-is: `ck_pose_images_storage_reference_required_when_valid`
        only requires a non-null value once `status = 'VALID'`.
        """
        image = PoseImage(
            pose_capture_set_id=capture_set_id,
            pose_type=pose_type,
            capture_source=capture_source,
            storage_reference=storage_reference,
            mime_type=mime_type,
            file_size_bytes=file_size_bytes,
            status="UPLOADED_CAPTURED",
        )
        self._db.add(image)
        self._db.flush()
        return image

    def mark_validating(self, pose_image: PoseImage) -> PoseImage:
        """Transition `UPLOADED_CAPTURED -> VALIDATING` (§6.2's state machine).

        The actual pose-correctness/image-quality validation pass that
        eventually resolves this to `VALID`/`REJECTED` is Phase 4's async
        CV pipeline (`PHASE2_TASKS.md` §10, out of scope here) — this
        method only records that a slot is now awaiting that pass.
        """
        pose_image.status = "VALIDATING"
        self._db.flush()
        return pose_image

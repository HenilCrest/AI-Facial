"""Seven-pose capture orchestration service (P2-API-001 through P2-API-006).

Composes the capture-set/pose-image repositories, the concurrency guards
already built for the DB layer (`pose_mutation_guard.py`, P2-DB-013), pose
image storage, and Phase 1's existing file-validation mechanism
(`upload/validators.py`, reused per P2-API-012) into the business logic
backing the capture-set and pose-upload endpoints (`router.py`).

The actual pose-correctness / image-quality CV pass that resolves a slot
from `VALIDATING` to `VALID`/`REJECTED` is Phase 4's async validation
pipeline (`PHASE2_TASKS.md` §10, `P2-VAL-*`, `pose_validation.py`) —
`submit_pose` only accepts a submission and marks it `VALIDATING`, per
`PHASE2_API_SPEC.md` §6.2's documented state machine; `run_validation_pipeline`
below is that pipeline's entry point, run on its own DB session from
`router.py::run_pose_validation_in_background` (mirrors
`analysis/router.py::run_pipeline_in_background`'s pattern exactly).
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from app.core.observability import record_stage_failure, stage_timer
from app.core.storage.base import StorageError
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import POSE_TYPES, PoseImage
from app.modules.capture.guidance import build_validation_response, derive_user_guidance
from app.modules.capture.pose_mutation_guard import (
    delete_pose_image_if_not_validating,
    finalize_pose_validation_if_still_validating,
    is_capture_set_mutable,
    replace_pose_image_if_not_validating,
)
from app.modules.capture.pose_validation import (
    PoseValidationConfig,
    SiblingSignature,
    run_pose_validation_pipeline,
)
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.capture.storage import PoseImageStorage
from app.modules.capture.validation_details import read_validation_details, write_validation_details
from app.modules.upload.validators import check_content_sanity, strip_exif, validate_upload

logger = logging.getLogger(__name__)

# User-facing rejection copy written to `pose_images.rejection_reason`.
# Internal check codes stay in `validation_details.rejection_reasons` only
# (`guidance.py` translates those into `user_guidance` for the client).
_REJECTION_VALIDATION_FAILED = (
    "This photo didn't pass our checks. Please follow the guidance below and retake it."
)
_REJECTION_STORAGE_FAILED = (
    "We couldn't save this photo after it passed validation. Please try submitting the same "
    "photo again — you don't need to retake it."
)

#: `pose_images.validation_version` value stamped by this pipeline
#: implementation — bumped if the check set/semantics change materially
#: (mirrors Phase 1's `schema_version`/`prompt_version` versioning posture).
VALIDATION_VERSION = "phase2-validation-v1"

_CAPTURE_SET_NOT_FOUND_MESSAGE = "No capture set was found with that id."
_CAPTURE_SET_FROZEN_MESSAGE = (
    "This capture set has already been submitted for analysis. "
    "Start a new analysis to capture again."
)
_POSE_STILL_VALIDATING_MESSAGE = "This pose is still being validated. Please wait and try again."
_INVALID_POSE_TYPE_MESSAGE = "'{pose_type}' is not one of the seven required poses."
# 2026-08-11 client direction (docs/superpowers/specs/2026-08-11-...): poses
# must now be captured in the fixed `POSE_TYPES` order, starting from
# FRONT_FACE — overrides the previously-confirmed "any order" requirement
# (PHASE2_API_SPEC.md §6/§31.2, PHASE2_PRD.md §21.2, PHASE2_REQUIREMENTS_ANALYSIS.md
# P2-FR-003). See `_next_expected_pose_type`/`_reset_later_slots` below.
_POSE_OUT_OF_ORDER_MESSAGE = (
    "Please complete {expected} first — poses must be captured in order."
)


@dataclass(frozen=True)
class PoseSlotView:
    """One entry of a capture set's `poses` object (§4.4)."""

    status: str
    capture_source: str | None
    rejection_reason: str | None
    validated_at: datetime | None


@dataclass(frozen=True)
class CaptureSetView:
    """Capture-set metadata plus derived per-pose progress (§4.2–§4.4)."""

    id: uuid.UUID
    status: str
    poses_completed: int
    poses_total: int
    created_at: datetime
    can_start_analysis: bool | None = None
    poses: dict[str, PoseSlotView] | None = None


@dataclass(frozen=True)
class PoseSubmissionResult:
    """`202` response body for `PUT .../poses/{poseType}` (§6.2).

    `clean_bytes`/`mime_type` are service-internal only (not part of the
    API response the router builds) — the router needs them to schedule
    the deferred validate-then-upload background task, since the image
    isn't in storage yet at this point (see `submit_pose`).
    """

    capture_set_id: uuid.UUID
    pose_type: str
    status: str
    capture_source: str
    pose_image_id: uuid.UUID
    clean_bytes: bytes
    mime_type: str


@dataclass(frozen=True)
class PoseRemovalResult:
    """`200` response body for `DELETE .../poses/{poseType}` (§10.1)."""

    capture_set_id: uuid.UUID
    pose_type: str
    status: str


@dataclass(frozen=True)
class PoseDetailView:
    """`200` response body for `GET .../poses/{poseType}` (§6.4)."""

    pose_type: str
    status: str
    capture_source: str | None
    rejection_reason: str | None
    validated_at: datetime | None
    validation: dict[str, Any] | None = None
    user_guidance: list[str] = field(default_factory=list)


def _validate_pose_type(pose_type: str) -> None:
    if pose_type not in POSE_TYPES:
        raise ValidationError(
            _INVALID_POSE_TYPE_MESSAGE.format(pose_type=pose_type),
            errors=[{"field": "pose_type", "code": "INVALID_POSE_TYPE"}],
        )


def _next_expected_pose_type(by_type: dict[str, PoseImage]) -> str | None:
    """Return the first pose_type (in `POSE_TYPES` order) that isn't yet `VALID`.

    `None` once all seven are `VALID`. Under this module's own order
    enforcement, everything before the returned pose_type is guaranteed
    already `VALID` — a submission is only ever accepted for this
    pose_type (first attempt or retry) or an earlier, already-`VALID` one
    being redone; anything later is rejected before it can create a gap
    (see `submit_pose`).
    """
    for pose_type in POSE_TYPES:
        image = by_type.get(pose_type)
        if image is None or image.status != "VALID":
            return pose_type
    return None


def _humanize_pose_type(pose_type: str) -> str:
    return pose_type.replace("_", " ").title()


class CaptureService:
    """Business logic for the Seven-Pose Capture module."""

    def __init__(
        self,
        db: Session,
        capture_set_repository: PoseCaptureSetRepository,
        pose_image_repository: PoseImageRepository,
        storage: PoseImageStorage,
    ) -> None:
        self._db = db
        self._capture_set_repository = capture_set_repository
        self._pose_image_repository = pose_image_repository
        self._storage = storage

    # -- Capture set lifecycle ------------------------------------------------

    def create_or_resume_capture_set(self, user_id: uuid.UUID) -> tuple[PoseCaptureSet, bool]:
        """Begin a capture, or return the existing `in_progress` one (§4.2).

        Returns:
            `(capture_set, created)` — `created` is `True` only when a new
            row was inserted, so the router can pick `201` vs `200`.
        """
        existing = self._capture_set_repository.get_active_in_progress(user_id)
        if existing is not None:
            return existing, False
        created = self._capture_set_repository.create(user_id)
        self._db.commit()
        return created, True

    def get_active_capture_set(self, user_id: uuid.UUID) -> PoseCaptureSet | None:
        """Return `user_id`'s `in_progress` capture set, or `None` (§4.3)."""
        return self._capture_set_repository.get_active_in_progress(user_id)

    def get_owned_capture_set(
        self, user_id: uuid.UUID, capture_set_id: uuid.UUID
    ) -> PoseCaptureSet:
        """Fetch a capture set the caller owns (§4.4).

        Raises `NotFoundError` (`404`) when the row doesn't exist at all,
        and `ForbiddenError` (`403`) when it exists but belongs to someone
        else — same split `API_SPEC.md` already establishes for uploaded
        images and analyses.
        """
        capture_set = self._capture_set_repository.get_by_id(capture_set_id)
        if capture_set is None:
            raise NotFoundError(
                _CAPTURE_SET_NOT_FOUND_MESSAGE,
                errors=[{"field": "capture_set_id", "code": "CAPTURE_SET_NOT_FOUND"}],
            )
        if capture_set.user_id != user_id:
            raise ForbiddenError("You do not have access to this capture set.")
        return capture_set

    def build_progress_view(self, capture_set: PoseCaptureSet) -> CaptureSetView:
        """Build the full capture-set-plus-progress view (§4.4).

        `poses_completed`/`can_start_analysis` are derived from the
        existing `pose_images` rows on every call, never a stored counter
        (`PHASE2_DATABASE.md` §2.5) — a pose_type with no row is reported
        as `PENDING`, so all seven keys are always present.
        """
        images = self._pose_image_repository.list_by_capture_set(capture_set.id)
        by_type = {image.pose_type: image for image in images}

        poses: dict[str, PoseSlotView] = {}
        valid_count = 0
        for pose_type in POSE_TYPES:
            image = by_type.get(pose_type)
            if image is None:
                poses[pose_type] = PoseSlotView(
                    status="PENDING", capture_source=None, rejection_reason=None, validated_at=None
                )
                continue
            poses[pose_type] = PoseSlotView(
                status=image.status,
                capture_source=image.capture_source,
                rejection_reason=image.rejection_reason,
                validated_at=image.validated_at,
            )
            if image.status == "VALID":
                valid_count += 1

        return CaptureSetView(
            id=capture_set.id,
            status=capture_set.status,
            poses_completed=valid_count,
            poses_total=len(POSE_TYPES),
            can_start_analysis=valid_count == len(POSE_TYPES),
            created_at=capture_set.created_at,
            poses=poses,
        )

    def build_summary_view(self, capture_set: PoseCaptureSet) -> CaptureSetView:
        """Build the lighter create-response view (§4.2) — no `poses`/`can_start_analysis`."""
        images = self._pose_image_repository.list_by_capture_set(capture_set.id)
        valid_count = sum(1 for image in images if image.status == "VALID")
        return CaptureSetView(
            id=capture_set.id,
            status=capture_set.status,
            poses_completed=valid_count,
            poses_total=len(POSE_TYPES),
            created_at=capture_set.created_at,
        )

    # -- Pose slot mutation -----------------------------------------------------

    def submit_pose(
        self,
        user_id: uuid.UUID,
        capture_set_id: uuid.UUID,
        pose_type: str,
        capture_source: str,
        data: bytes,
        declared_mime_type: str,
    ) -> PoseSubmissionResult:
        """Accept a pose submission (initial upload, replace, or recapture) (§6.2).

        Raises:
            NotFoundError/ForbiddenError: capture set doesn't exist or isn't owned (§6.2).
            ValidationError: `pose_type` isn't one of the seven confirmed
                values (`422 INVALID_POSE_TYPE`), or the file fails Phase
                1's basic file-validation mechanism, reused per P2-API-012
                (`422`).
            ConflictError: capture set is frozen (`409 CAPTURE_SET_FROZEN`),
                the slot is currently `VALIDATING` (`409
                POSE_STILL_VALIDATING`, per §9/§31's concurrency guard), or
                `pose_type` is later than the current next-expected pose in
                `POSE_TYPES` order (`409 POSE_OUT_OF_ORDER`, 2026-08-11
                client direction — see `_next_expected_pose_type`).
            PayloadTooLargeError/UnsupportedMediaTypeError: same meaning
                as Phase 1's image upload (`413`/`415`).
        """
        capture_set = self.get_owned_capture_set(user_id, capture_set_id)
        _validate_pose_type(pose_type)

        if not is_capture_set_mutable(capture_set):
            raise ConflictError(
                _CAPTURE_SET_FROZEN_MESSAGE,
                errors=[{"field": "capture_set_id", "code": "CAPTURE_SET_FROZEN"}],
            )

        by_type = {
            image.pose_type: image
            for image in self._pose_image_repository.list_by_capture_set(capture_set.id)
        }
        existing_slot = by_type.get(pose_type)
        if existing_slot is not None and existing_slot.status == "VALIDATING":
            raise ConflictError(
                _POSE_STILL_VALIDATING_MESSAGE,
                errors=[{"field": "pose_type", "code": "POSE_STILL_VALIDATING"}],
            )

        expected = _next_expected_pose_type(by_type)
        expected_index = POSE_TYPES.index(expected) if expected is not None else len(POSE_TYPES)
        submitted_index = POSE_TYPES.index(pose_type)
        if submitted_index > expected_index:
            raise ConflictError(
                _POSE_OUT_OF_ORDER_MESSAGE.format(expected=_humanize_pose_type(expected)),  # type: ignore[arg-type]
                errors=[{"field": "pose_type", "code": "POSE_OUT_OF_ORDER"}],
            )
        # Redoing an earlier, already-VALID pose — everything after it must
        # be reset, since those poses were validated (including cross-slot
        # face-identity matching) against a photo that's about to no longer
        # exist. Computed now, before this submission changes `by_type`.
        is_redo_of_earlier = submitted_index < expected_index

        # Reuses Phase 1's exact file-validation mechanism (type/size/basic
        # content checks + EXIF strip), applied per pose slot (P2-API-012).
        # No new numeric limit is introduced — BLK-20 leaves the final
        # limits open; `validate_upload`'s existing constants apply as-is.
        image = validate_upload(data, declared_mime_type)
        rejection_reason = check_content_sanity(image)
        if rejection_reason is not None:
            raise ValidationError(
                rejection_reason,
                errors=[{"field": "file", "code": "guideline_failed", "message": rejection_reason}],
            )
        clean_bytes = strip_exif(image, declared_mime_type)

        # Not uploaded to R2 here — `storage_reference` stays `None` until
        # the image passes Phase 4's CV validation pipeline (run in the
        # background, scheduled by the router after this call returns).
        # A rejected photo therefore never touches R2 storage at all.
        if existing_slot is None:
            slot = self._pose_image_repository.create_slot(
                capture_set.id,
                pose_type,
                storage_reference=None,
                mime_type=declared_mime_type,
                file_size_bytes=len(clean_bytes),
                capture_source=capture_source,
            )
        else:
            applied = replace_pose_image_if_not_validating(
                self._db,
                pose_image_id=existing_slot.id,
                storage_reference=None,
                mime_type=declared_mime_type,
                file_size_bytes=len(clean_bytes),
                capture_source=capture_source,
            )
            if not applied:
                # Lost the race between the check above and this CAS — the
                # slot started validating in between. Same documented
                # outcome as the pre-check, per §9/§31.
                raise ConflictError(
                    _POSE_STILL_VALIDATING_MESSAGE,
                    errors=[{"field": "pose_type", "code": "POSE_STILL_VALIDATING"}],
                )
            self._db.refresh(existing_slot)
            slot = existing_slot

        if is_redo_of_earlier:
            self._reset_later_slots(by_type, pose_type)

        slot = self._pose_image_repository.mark_validating(slot)
        self._db.commit()
        return PoseSubmissionResult(
            capture_set_id=capture_set.id,
            pose_type=pose_type,
            status=slot.status,
            capture_source=slot.capture_source,
            pose_image_id=slot.id,
            clean_bytes=clean_bytes,
            mime_type=declared_mime_type,
        )

    def get_pose_detail(
        self, user_id: uuid.UUID, capture_set_id: uuid.UUID, pose_type: str
    ) -> PoseDetailView:
        """Return the full validation-detail view for one slot (§6.4).

        A slot with no submission yet (no row) is `PENDING`/`validation:
        null` — not `404` — matching §4.4's "all seven keys always present"
        principle.
        """
        capture_set = self.get_owned_capture_set(user_id, capture_set_id)
        _validate_pose_type(pose_type)

        slot = self._pose_image_repository.get_slot(capture_set.id, pose_type)
        if slot is None:
            return PoseDetailView(
                pose_type=pose_type,
                status="PENDING",
                capture_source=None,
                rejection_reason=None,
                validated_at=None,
            )

        validation: dict[str, Any] | None = None
        user_guidance: list[str] = []
        if slot.validation_details is not None:
            details = read_validation_details(slot.validation_details)
            validation = build_validation_response(details)
            user_guidance = derive_user_guidance(details)

        return PoseDetailView(
            pose_type=slot.pose_type,
            status=slot.status,
            capture_source=slot.capture_source,
            rejection_reason=slot.rejection_reason,
            validated_at=slot.validated_at,
            validation=validation,
            user_guidance=user_guidance,
        )

    def remove_pose(
        self, user_id: uuid.UUID, capture_set_id: uuid.UUID, pose_type: str
    ) -> PoseRemovalResult:
        """Remove a pose submission, returning the slot to `PENDING` (§10.1).

        Removing an already-`PENDING` slot (no row) is a no-op success,
        matching idempotent `DELETE` semantics — not `404`.
        """
        capture_set = self.get_owned_capture_set(user_id, capture_set_id)
        _validate_pose_type(pose_type)

        if not is_capture_set_mutable(capture_set):
            raise ConflictError(
                _CAPTURE_SET_FROZEN_MESSAGE,
                errors=[{"field": "capture_set_id", "code": "CAPTURE_SET_FROZEN"}],
            )

        slot = self._pose_image_repository.get_slot(capture_set.id, pose_type)
        if slot is None:
            return PoseRemovalResult(
                capture_set_id=capture_set.id, pose_type=pose_type, status="PENDING"
            )
        if slot.status == "VALIDATING":
            raise ConflictError(
                _POSE_STILL_VALIDATING_MESSAGE,
                errors=[{"field": "pose_type", "code": "POSE_STILL_VALIDATING"}],
            )

        deleted = delete_pose_image_if_not_validating(self._db, pose_image_id=slot.id)
        if not deleted:
            raise ConflictError(
                _POSE_STILL_VALIDATING_MESSAGE,
                errors=[{"field": "pose_type", "code": "POSE_STILL_VALIDATING"}],
            )

        # 2026-08-11 client direction: removing a pose invalidates any
        # later poses' cross-slot face-identity comparisons the same way
        # replacing one does (`submit_pose`) — cascade-reset them too.
        by_type = {
            image.pose_type: image
            for image in self._pose_image_repository.list_by_capture_set(capture_set.id)
        }
        self._reset_later_slots(by_type, pose_type)

        self._db.commit()
        return PoseRemovalResult(
            capture_set_id=capture_set.id, pose_type=pose_type, status="PENDING"
        )

    def _reset_later_slots(self, by_type: dict[str, PoseImage], from_pose_type: str) -> None:
        """Delete every existing slot later than `from_pose_type` in `POSE_TYPES` order.

        Called when an earlier, already-`VALID` pose is replaced
        (`submit_pose`) or removed (`remove_pose`) — 2026-08-11 client
        direction. Those later poses were validated, including cross-slot
        face-identity matching, against a photo that no longer exists, so
        their `VALID`/`REJECTED` state is no longer trustworthy and they
        must be recaptured. Reuses the same CAS-guarded delete `remove_pose`
        already uses on its own slot, so a later slot that's mid-validation
        is safely skipped (superseded, not corrupted) rather than deleted
        out from under an in-flight pipeline run — it will simply discard
        its own result on completion (`run_validation_pipeline`'s existing
        "slot is no longer VALIDATING — skipping" guard).
        """
        from_index = POSE_TYPES.index(from_pose_type)
        for pose_type in POSE_TYPES[from_index + 1 :]:
            image = by_type.get(pose_type)
            if image is not None:
                delete_pose_image_if_not_validating(self._db, pose_image_id=image.id)

    # -- Phase 4: async validation pipeline (P2-VAL-002–007) --------------------

    def _build_sibling_signatures(self, slot: PoseImage) -> list[SiblingSignature]:
        """Build the cross-slot comparison set for `slot`'s duplicate/identity checks.

        Only includes this capture set's other currently-`VALID` slots —
        the same "VALID counts, others don't" treatment `build_progress_view`
        already uses (`PHASE2_DATABASE.md` §2.5). A sibling whose stored
        `validation_details` doesn't parse (unexpected — see `CLAUDE.md`
        §13's "never trust... until schema-validated") is skipped with a
        warning rather than failing this slot's own validation over it.
        """
        siblings: list[SiblingSignature] = []
        for image in self._pose_image_repository.list_by_capture_set(slot.pose_capture_set_id):
            if image.id == slot.id or image.status != "VALID" or image.validation_details is None:
                continue
            try:
                details = read_validation_details(image.validation_details)
            except ValueError:
                logger.warning(
                    "Pose validation: sibling slot %s has unreadable validation_details — "
                    "skipping for cross-slot checks.",
                    image.id,
                )
                continue
            siblings.append(
                SiblingSignature(
                    pose_type=image.pose_type,
                    content_hash=details["content_hash"],
                    identity_signature=details["identity_signature"],
                )
            )
        return siblings

    def run_validation_pipeline(
        self,
        pose_image_id: uuid.UUID,
        user_id: uuid.UUID,
        image_bytes: bytes,
        mime_type: str,
        config: PoseValidationConfig,
    ) -> None:
        """Run the pose/image-quality validation pipeline for one slot.

        Scheduled from `router.py::run_pose_validation_in_background` after
        every `submit_pose` call (initial upload, replace, recapture,
        re-upload — P2-VAL-008: the single upsert contract re-enters this
        same pipeline on every retry). Resolves the slot from `VALIDATING`
        to `VALID`/`REJECTED` (P2-VAL-007) via the CAS-guarded
        `finalize_pose_validation_if_still_validating`, so a stale run that
        lost the race to a concurrent replace/remove is silently discarded
        rather than corrupting a newer submission's state.

        `image_bytes` is the already type/size/EXIF-validated submission
        from `submit_pose` — nothing has been written to R2 yet. This
        method is the only place a pose image is ever uploaded, and it
        only uploads once CV validation has already passed
        (`overall_usable=True`): a rejected photo never touches storage.
        If the upload itself then fails, the slot is finalized `REJECTED`
        with a user-facing storage failure message (distinct from a CV
        rejection reason) so the user knows to simply retry the same
        photo, not retake it.

        A missing/already-settled slot is logged and treated as a no-op
        rather than raised — this runs with no request left to receive an
        exception (mirrors `analysis/service.py::run_pipeline`'s "no
        ambiguous pipeline state" posture, `CLAUDE.md` §15).
        """
        slot = self._pose_image_repository.get_by_id(pose_image_id)
        if slot is None:
            logger.info("Pose validation: slot %s no longer exists — skipping.", pose_image_id)
            return
        if slot.status != "VALIDATING":
            logger.info(
                "Pose validation: slot %s is %s, not VALIDATING — skipping (superseded).",
                pose_image_id,
                slot.status,
            )
            return

        sibling_signatures = tuple(self._build_sibling_signatures(slot))

        # P2-OBS-002: per-pose validation duration, logged and queryable
        # (`PHASE2_TASKS.md` §22) — establishes the baseline the async
        # polling-cadence assumption in `PHASE2_API_SPEC.md` §8 depends on.
        with stage_timer(
            logger,
            "pose_validation",
            pose_image_id=slot.id,
            pose_capture_set_id=slot.pose_capture_set_id,
            pose_type=slot.pose_type,
        ):
            details = run_pose_validation_pipeline(
                slot.pose_type, image_bytes, config, sibling_signatures=sibling_signatures
            )
        payload = write_validation_details(details)
        cv_overall_usable = details["overall_usable"]
        final_overall_usable = cv_overall_usable
        final_rejection_reason = None if cv_overall_usable else _REJECTION_VALIDATION_FAILED
        if not cv_overall_usable:
            record_stage_failure("pose_validation")

        storage_reference: str | None = None
        if cv_overall_usable:
            try:
                storage_reference = self._storage.save(
                    user_id, slot.pose_capture_set_id, slot.pose_type, mime_type, image_bytes
                )
            except StorageError:
                logger.error(
                    "Pose validation: slot %s passed validation but storage write failed.",
                    pose_image_id,
                    exc_info=True,
                )
                final_overall_usable = False
                final_rejection_reason = _REJECTION_STORAGE_FAILED
                record_stage_failure("pose_validation")

        applied = finalize_pose_validation_if_still_validating(
            self._db,
            pose_image_id=slot.id,
            validation_details=payload,
            validation_version=VALIDATION_VERSION,
            overall_usable=final_overall_usable,
            rejection_reason=final_rejection_reason,
            storage_reference=storage_reference,
        )
        if applied:
            self._db.commit()
            logger.info(
                "Pose validation: slot %s resolved to %s.",
                pose_image_id,
                "VALID" if final_overall_usable else "REJECTED",
            )
        else:
            self._db.rollback()
            if storage_reference is not None:
                try:
                    self._storage.delete(storage_reference)
                except StorageError:
                    logger.error(
                        "Pose validation: slot %s superseded after upload — failed to delete "
                        "the now-orphaned uploaded object.",
                        pose_image_id,
                        exc_info=True,
                    )
            logger.info(
                "Pose validation: slot %s was superseded before this result could apply.",
                pose_image_id,
            )

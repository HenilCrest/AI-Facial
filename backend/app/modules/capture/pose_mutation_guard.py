"""Pose-mutation concurrency guards (P2-DB-013, PHASE2_DATABASE.md §17).

Two of the three documented races in §17 are closed by an
application-level guard rather than a database trigger (§5.2):

- **Replace-during-validation**: `replace_pose_image_if_not_validating`
  implements the compare-and-swap `UPDATE ... WHERE status != 'VALIDATING'`
  pattern — a replace that lands mid-validation is blocked; if validation
  settles first, the replace proceeds against the now-settled row.
- **Remove-during-freeze**: `is_capture_set_mutable` is the guard a
  remove/replace/upload call site must check before touching a
  `pose_images` row — no mutation is permitted once the parent
  `pose_capture_sets.status` is `frozen`.

The third race (two concurrent Start Analysis requests) is closed at
the database level by `facial_analyses`' `UNIQUE (pose_capture_set_id)`
constraint (P2-DB-009) and exercised by `freeze_capture_set_and_create_analysis`
(P2-DB-004) — no application-level guard is needed for it.

`delete_pose_image_if_not_validating` (P2-API-006, `PHASE2_API_SPEC.md`
§10.1) extends the same compare-and-swap pattern to `DELETE
.../poses/{poseType}` — a remove attempted mid-validation is blocked by
the identical `WHERE status != 'VALIDATING'` guard `replace_pose_image_if_not_validating`
already uses, so both mutation paths share one race-closing mechanism.
It deletes the row outright rather than resetting it in place: `capture_source`
is `NOT NULL` (§2.3), so a "cleared" row cannot be represented in place —
"returns the slot to `PENDING`" (§10.1) is achieved the same way an
untouched slot already reads as `PENDING` (§4.4's per-read default for a
pose_type with no row), matching "logical removal only" (P2-API-006 —
the physical R2 object is not deleted here, only this row).

`finalize_pose_validation_if_still_validating` (P2-VAL-007,
`PHASE2_DATABASE.md` §3.1) closes a fourth race the same way: Phase 4's
async validation pipeline computes its result against whatever image was
`VALIDATING` when it started, but a replace/re-upload may have landed in
the meantime (resetting the row to `UPLOADED_CAPTURED` and clearing
`validation_details`, per `replace_pose_image_if_not_validating` above).
The `WHERE status = 'VALIDATING'` guard ensures a stale pipeline result
can never overwrite a newer submission's in-flight state — if the row has
moved on, the finalize is a no-op and the (now-irrelevant) result is
simply discarded.
"""

import uuid
from typing import Any, cast

from sqlalchemy import delete, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage


def is_capture_set_mutable(capture_set: PoseCaptureSet) -> bool:
    """Return whether `capture_set`'s child `pose_images` rows may still be mutated.

    Every pose upload/replace/remove call site must check this before
    writing — once `frozen`, no further mutation is permitted (§5.1/§5.2).
    """
    return capture_set.status == "in_progress"


def replace_pose_image_if_not_validating(
    db: Session,
    *,
    pose_image_id: uuid.UUID,
    storage_reference: str | None,
    mime_type: str,
    file_size_bytes: int,
    capture_source: str,
) -> bool:
    """Replace a pose slot's image, guarded against a mid-validation race (§17).

    Uses the existing `status` column as the compare-and-swap lock
    signal — no new column is introduced. If the row is currently
    `VALIDATING`, the update is a no-op (0 rows affected) and the
    caller should reject the request; otherwise the slot is reset to
    `UPLOADED_CAPTURED` with `validation_details` cleared, ready for
    re-validation.

    `storage_reference` is `None` here too (see `PoseImageRepository.create_slot`)
    — the new submission isn't uploaded to R2 until it passes validation.

    Returns:
        `True` if the replace was applied, `False` if blocked because
        the row was `VALIDATING` at the moment of the update.
    """
    result = cast(
        "CursorResult[Any]",
        db.execute(
            update(PoseImage)
            .where(PoseImage.id == pose_image_id, PoseImage.status != "VALIDATING")
            .values(
                storage_reference=storage_reference,
                mime_type=mime_type,
                file_size_bytes=file_size_bytes,
                capture_source=capture_source,
                status="UPLOADED_CAPTURED",
                validation_details=None,
                validation_version=None,
                rejection_reason=None,
                validated_at=None,
            )
        ),
    )
    return result.rowcount > 0


def delete_pose_image_if_not_validating(db: Session, *, pose_image_id: uuid.UUID) -> bool:
    """Delete a pose slot's row, guarded against the same mid-validation race (§17).

    Mirrors `replace_pose_image_if_not_validating`'s compare-and-swap: a
    remove attempted while `status = 'VALIDATING'` is a no-op (0 rows
    affected) and the caller should reject the request with `409`.

    Returns:
        `True` if the delete was applied, `False` if blocked because the
        row was `VALIDATING` at the moment of the delete.
    """
    result = cast(
        "CursorResult[Any]",
        db.execute(
            delete(PoseImage).where(PoseImage.id == pose_image_id, PoseImage.status != "VALIDATING")
        ),
    )
    return result.rowcount > 0


def finalize_pose_validation_if_still_validating(
    db: Session,
    *,
    pose_image_id: uuid.UUID,
    validation_details: dict[str, Any],
    validation_version: str,
    overall_usable: bool,
    rejection_reason: str | None,
    storage_reference: str | None = None,
) -> bool:
    """Transition `VALIDATING -> VALID`/`REJECTED`, guarded against the race above (P2-VAL-007).

    Writes `validation_details`, `validation_version`, `rejection_reason`,
    and `validated_at` atomically with the status transition. Uses the
    existing `status` column as the compare-and-swap lock signal, mirroring
    `replace_pose_image_if_not_validating`'s pattern exactly.

    `storage_reference` is only ever passed (non-`None`) when
    `overall_usable` is `True` — the caller only uploads the image to R2
    once validation has already passed, so a rejected submission's row
    keeps `storage_reference = NULL`. If this finalize call itself loses
    the race (returns `False`) after an upload already happened, the
    caller is responsible for deleting the now-orphaned R2 object.

    Returns:
        `True` if the finalize was applied, `False` if the row had already
        moved off `VALIDATING` (superseded by a concurrent replace/remove)
        by the time this ran — the caller should discard the result rather
        than treat this as an error.
    """
    new_status = "VALID" if overall_usable else "REJECTED"
    values: dict[str, Any] = {
        "status": new_status,
        "validation_details": validation_details,
        "validation_version": validation_version,
        "rejection_reason": rejection_reason,
        "validated_at": func.now(),
    }
    if storage_reference is not None:
        values["storage_reference"] = storage_reference
    result = cast(
        "CursorResult[Any]",
        db.execute(
            update(PoseImage)
            .where(PoseImage.id == pose_image_id, PoseImage.status == "VALIDATING")
            .values(**values)
        ),
    )
    return result.rowcount > 0

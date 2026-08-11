"""Pose-image storage key wiring (P2-API-004, `PHASE2_ARCHITECTURE.md` §5.3).

Builds the storage key convention for seven-pose captures on top of the
same backend-agnostic `StorageBackend` abstraction Phase 1's image upload
already uses (`app/modules/upload/storage.py`) — no new bucket is
introduced (`PHASE2_ARCHITECTURE.md` §5.3 treats `storage_reference` as an
opaque, application-owned key and does not define a new bucket for pose
originals), so pose images share the existing `r2_images_bucket_name`.
"""

import uuid

from app.core.storage.base import StorageBackend
from app.modules.upload.validators import ALLOWED_MIME_TYPES


def build_pose_image_key(
    user_id: uuid.UUID, capture_set_id: uuid.UUID, pose_type: str, mime_type: str
) -> str:
    """Build a collision-proof, non-guessable storage key for one pose submission.

    Nested under `poses/{user_id}/{capture_set_id}/{pose_type}/` so every
    submission for a slot (including replaces) is grouped per capture set
    and per pose, with a fresh random token guaranteeing uniqueness and
    making enumeration of other users' images infeasible — mirrors
    `upload/storage.py::build_image_key`'s reasoning.

    Args:
        user_id: Owner of the capture set, from the authenticated identity.
        capture_set_id: The parent capture set.
        pose_type: One of the seven confirmed `pose_type` values.
        mime_type: One of `ALLOWED_MIME_TYPES`, selecting the file extension.

    Returns:
        A storage key of the form
        `poses/{user_id}/{capture_set_id}/{pose_type}/{token}.{ext}`.
    """
    extension = ALLOWED_MIME_TYPES[mime_type]
    return f"poses/{user_id}/{capture_set_id}/{pose_type}/{uuid.uuid4()}.{extension}"


class PoseImageStorage:
    """Binds the generic `StorageBackend` to the pose-image key convention."""

    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend

    def save(
        self,
        user_id: uuid.UUID,
        capture_set_id: uuid.UUID,
        pose_type: str,
        mime_type: str,
        data: bytes,
    ) -> str:
        """Persist `data` under a fresh pose-image key and return its storage_reference."""
        key = build_pose_image_key(user_id, capture_set_id, pose_type, mime_type)
        return self._backend.save(key, data)

    def read(self, storage_reference: str) -> bytes:
        """Return the raw bytes previously saved under `storage_reference`."""
        return self._backend.read(storage_reference)

    def delete(self, storage_reference: str) -> None:
        """Delete the object at `storage_reference`.

        Used by `capture/service.py::run_validation_pipeline` to clean up
        an orphaned upload — the image passed validation and was uploaded,
        but a concurrent replace/remove superseded the slot before the
        result could be finalized, so the just-uploaded object is no
        longer referenced by any row.
        """
        self._backend.delete(storage_reference)

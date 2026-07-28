"""Image-specific storage key wiring (TASK-7.1, `ARCHITECTURE.md` §4.4).

Builds the storage key naming convention for uploaded images on top of the
storage-backend-agnostic abstraction from `core/storage/base.py`
(TASK-3.4), so the concrete backend (Replit-native filesystem vs. an
external object store, Open Item #3) stays a one-file swap later.
"""

import uuid

from app.core.storage.base import StorageBackend
from app.modules.upload.validators import ALLOWED_MIME_TYPES


def build_image_key(user_id: uuid.UUID, mime_type: str) -> str:
    """Build a collision-proof, non-guessable storage key for an uploaded image.

    Nested under `images/{user_id}/` for per-user organization, with a
    fresh random token — not the database row's id, which doesn't exist
    yet at save time — guaranteeing uniqueness and making enumeration of
    other users' images infeasible (TASK-7.1 acceptance criteria).

    Args:
        user_id: Owner of the image, from the authenticated identity.
        mime_type: One of `ALLOWED_MIME_TYPES`, selecting the file extension.

    Returns:
        A storage key of the form `images/{user_id}/{token}.{ext}`.
    """
    extension = ALLOWED_MIME_TYPES[mime_type]
    return f"images/{user_id}/{uuid.uuid4()}.{extension}"


class ImageStorage:
    """Binds the generic `StorageBackend` to the image key convention."""

    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend

    def save(self, user_id: uuid.UUID, mime_type: str, data: bytes) -> str:
        """Persist `data` under a fresh image key and return its storage_reference."""
        key = build_image_key(user_id, mime_type)
        return self._backend.save(key, data)

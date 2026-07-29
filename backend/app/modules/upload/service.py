"""Upload orchestration service (TASK-7.5): validation -> storage -> persistence.

`ARCHITECTURE.md` §5 describes this transition as "entirely
deterministic... can run synchronously or in a fast background step" — it
runs synchronously here within the request, matching the lean, no
queue/background-infra-yet posture for Phase 1 (`ARCHITECTURE.md` §12).
"""

import logging
import uuid

from app.core.exceptions import AppError, ForbiddenError, NotFoundError
from app.core.storage.base import StorageError
from app.db.models.uploaded_image import UploadedImage
from app.modules.upload.repository import UploadedImageRepository
from app.modules.upload.storage import ImageStorage
from app.modules.upload.validators import check_content_sanity, strip_exif, validate_upload

logger = logging.getLogger(__name__)


class UploadService:
    """Business logic for the Image Upload Module."""

    def __init__(self, repository: UploadedImageRepository, storage: ImageStorage) -> None:
        self._repository = repository
        self._storage = storage

    def upload_image(
        self, user_id: uuid.UUID, data: bytes, declared_mime_type: str
    ) -> UploadedImage:
        """Validate, store, and persist an uploaded facial photo (§8.4).

        A valid image results in `validation_status = 'valid'`; a
        sanity-check failure results in `'rejected'` with a populated
        `rejection_reason` — both paths persist a row (TASK-7.5 acceptance
        criteria).

        Raises:
            ValidationError: The file is empty or unreadable (`422`) —
                blocks the request outright, no row is created.
            PayloadTooLargeError: The file exceeds the size limit (`413`)
                — blocks the request outright, no row is created.
            UnsupportedMediaTypeError: The file format isn't accepted
                (`415`) — blocks the request outright, no row is created.
            AppError: The storage backend write failed (`500`) — logged
                here with the failing user/module context before the
                generic client-facing message is returned.
        """
        image = validate_upload(data, declared_mime_type)
        rejection_reason = check_content_sanity(image)
        clean_bytes = strip_exif(image, declared_mime_type)

        try:
            storage_reference = self._storage.save(user_id, declared_mime_type, clean_bytes)
        except StorageError:
            logger.error("Upload for user %s: storage write failed.", user_id, exc_info=True)
            raise AppError("The uploaded image could not be stored. Please try again.") from None

        return self._repository.create(
            user_id=user_id,
            storage_reference=storage_reference,
            mime_type=declared_mime_type,
            file_size_bytes=len(clean_bytes),
            validation_status="rejected" if rejection_reason else "valid",
            rejection_reason=rejection_reason,
        )

    def get_image(self, user_id: uuid.UUID, image_id: uuid.UUID) -> UploadedImage:
        """Fetch an uploaded image the caller owns (§8.5).

        Raises `NotFoundError` (`404`) when the row doesn't exist at all,
        and `ForbiddenError` (`403`) when it exists but belongs to someone
        else, matching the ownership rule in `API_SPEC.md` §8.5 (§8.3).
        """
        image = self._repository.get_by_id(image_id)
        if image is None:
            raise NotFoundError("No uploaded image was found with that id.")
        if image.user_id != user_id:
            raise ForbiddenError("You do not have access to this uploaded image.")
        return image

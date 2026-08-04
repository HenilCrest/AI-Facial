"""Upload orchestration service (TASK-7.5): validation -> storage -> persistence.

`ARCHITECTURE.md` §5 describes this transition as "entirely
deterministic... can run synchronously or in a fast background step" — it
runs synchronously here within the request, matching the lean, no
queue/background-infra-yet posture for Phase 1 (`ARCHITECTURE.md` §12).

Guideline evaluation (`guideline_checks.py`) runs after EXIF strip so the
on-screen Qoves-style checklist is actually enforced (PRD.md FR-006/FR-007),
not merely displayed.

**Client-directed (2026-08-04):** a photo is written to storage (R2 / local)
and persisted in `uploaded_images` **only** when every check passes. A
failed validation raises `ValidationError` (422) with the rejection reason
and per-item guideline outcomes — no object is stored, no DB row is created.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from app.core.exceptions import AppError, ForbiddenError, NotFoundError, ValidationError
from app.core.responses import ApiErrorDetail
from app.core.storage.base import StorageError
from app.db.models.uploaded_image import UploadedImage
from app.modules.upload.guideline_checks import (
    GUIDELINE_IDS,
    GuidelineCheck,
    evaluate_photo_guidelines,
)
from app.modules.upload.repository import UploadedImageRepository
from app.modules.upload.storage import ImageStorage
from app.modules.upload.validators import check_content_sanity, strip_exif, validate_upload

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class UploadResult:
    """Persisted image row plus the checklist outcomes for the API response."""

    image: UploadedImage
    guideline_checks: tuple[GuidelineCheck, ...]


def _guideline_errors(checks: tuple[GuidelineCheck, ...]) -> list[ApiErrorDetail]:
    """Encode per-item checklist outcomes on a 422 so the UI can render them."""
    return [
        {
            "field": check.id,
            "code": "guideline_passed" if check.passed else "guideline_failed",
            "message": check.message or "",
        }
        for check in checks
    ]


class UploadService:
    """Business logic for the Image Upload Module."""

    def __init__(self, repository: UploadedImageRepository, storage: ImageStorage) -> None:
        self._repository = repository
        self._storage = storage

    def upload_image(
        self, user_id: uuid.UUID, data: bytes, declared_mime_type: str
    ) -> UploadResult:
        """Validate in memory first; store + persist only when the photo passes.

        Raises:
            ValidationError: Empty/unreadable file, or the photo fails
                content-sanity / photo guidelines (`422`) — nothing is
                written to R2/local storage and no `uploaded_images` row
                is created. Guideline failures include per-item outcomes
                in `errors` for the checklist UI.
            PayloadTooLargeError: The file exceeds the size limit (`413`).
            UnsupportedMediaTypeError: The file format isn't accepted (`415`).
            AppError: The storage backend write failed (`500`) after the
                photo already passed validation.
        """
        image = validate_upload(data, declared_mime_type)
        rejection_reason = check_content_sanity(image)
        clean_bytes = strip_exif(image, declared_mime_type)

        guideline_checks: tuple[GuidelineCheck, ...]
        if rejection_reason is None:
            evaluation = evaluate_photo_guidelines(clean_bytes)
            guideline_checks = evaluation.checks
            rejection_reason = evaluation.rejection_reason
        else:
            # Dimension failure — mark every guideline failed with that reason
            # so the UI still shows a complete checklist outcome.
            guideline_checks = tuple(
                GuidelineCheck(id=item_id, passed=False, message=rejection_reason)
                for item_id in GUIDELINE_IDS
            )

        if rejection_reason is not None:
            raise ValidationError(
                rejection_reason,
                errors=_guideline_errors(guideline_checks),
            )

        try:
            storage_reference = self._storage.save(user_id, declared_mime_type, clean_bytes)
        except StorageError:
            logger.error(
                "Upload for user %s: storage write failed.", user_id, exc_info=True
            )
            raise AppError(
                "The uploaded image could not be stored. Please try again."
            ) from None

        row = self._repository.create(
            user_id=user_id,
            storage_reference=storage_reference,
            mime_type=declared_mime_type,
            file_size_bytes=len(clean_bytes),
            validation_status="valid",
            rejection_reason=None,
        )
        return UploadResult(image=row, guideline_checks=guideline_checks)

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

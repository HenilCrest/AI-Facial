"""Uploaded image metadata repository (TASK-7.4).

The only code path that touches the `uploaded_images` table directly
(`DATABASE.md` §5.3) — the service layer never issues raw SQLAlchemy
queries against it itself.
"""

import uuid

from sqlalchemy.orm import Session

from app.db.models.uploaded_image import UploadedImage


class UploadedImageRepository:
    """Data access for the `uploaded_images` table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self,
        user_id: uuid.UUID,
        storage_reference: str,
        mime_type: str,
        file_size_bytes: int,
        validation_status: str,
        rejection_reason: str | None,
    ) -> UploadedImage:
        """Persist a new uploaded-image row.

        Rejected outcomes are persisted too, never discarded, per
        `DATABASE.md` §5.3 and `API_SPEC.md` §8.4 Business Rules — this
        lets the frontend show a specific reason and preserves the
        audit trail of the failed attempt.
        """
        image = UploadedImage(
            user_id=user_id,
            storage_reference=storage_reference,
            mime_type=mime_type,
            file_size_bytes=file_size_bytes,
            validation_status=validation_status,
            rejection_reason=rejection_reason,
        )
        self._db.add(image)
        self._db.flush()
        return image

    def get_by_id(self, image_id: uuid.UUID) -> UploadedImage | None:
        """Return the image with `image_id`, or `None` if it doesn't exist.

        Ownership is not checked here — that is the service layer's
        responsibility (`API_SPEC.md` §8.5 distinguishes `403` not-owner
        from `404` not-found).
        """
        return self._db.get(UploadedImage, image_id)

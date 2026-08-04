"""Integration tests for the uploaded-image repository (TASK-7.4)."""

import uuid

from sqlalchemy.orm import Session

from app.db.models.user import User
from app.modules.upload.repository import UploadedImageRepository


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


class TestCreate:
    def test_creates_a_valid_image_row(self, db_session: Session) -> None:
        user = _make_user(db_session)
        repository = UploadedImageRepository(db_session)

        image = repository.create(
            user_id=user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
            rejection_reason=None,
        )

        assert image.id is not None
        assert image.validation_status == "valid"
        assert image.rejection_reason is None

    def test_schema_still_allows_a_legacy_rejected_row_without_storage(
        self, db_session: Session
    ) -> None:
        """Older rejected rows may exist with null storage_reference; the
        column remains nullable for that migration path. New rejects are
        never created by the service (they raise 422 instead)."""
        user = _make_user(db_session)
        repository = UploadedImageRepository(db_session)

        # Direct ORM insert of a legacy-shaped rejected row (no storage file).
        from app.db.models.uploaded_image import UploadedImage

        image = UploadedImage(
            user_id=user.id,
            storage_reference=None,
            mime_type="image/jpeg",
            file_size_bytes=512,
            validation_status="rejected",
            rejection_reason="Image is too small to analyze.",
        )
        db_session.add(image)
        db_session.flush()

        fetched = repository.get_by_id(image.id)
        assert fetched is not None
        assert fetched.validation_status == "rejected"
        assert fetched.storage_reference is None


class TestGetById:
    def test_returns_none_for_a_missing_id(self, db_session: Session) -> None:
        repository = UploadedImageRepository(db_session)
        missing_id = uuid.UUID("00000000-0000-0000-0000-000000000000")

        assert repository.get_by_id(missing_id) is None

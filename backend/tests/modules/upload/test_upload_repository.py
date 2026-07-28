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

    def test_persists_a_rejected_image_rather_than_discarding_it(self, db_session: Session) -> None:
        """DATABASE.md §5.3 / API_SPEC.md §8.4: rejected uploads are still stored."""
        user = _make_user(db_session)
        repository = UploadedImageRepository(db_session)

        image = repository.create(
            user_id=user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=512,
            validation_status="rejected",
            rejection_reason="Image is too small to analyze.",
        )

        fetched = repository.get_by_id(image.id)
        assert fetched is not None
        assert fetched.validation_status == "rejected"
        assert fetched.rejection_reason == "Image is too small to analyze."


class TestGetById:
    def test_returns_none_for_a_missing_id(self, db_session: Session) -> None:
        repository = UploadedImageRepository(db_session)
        missing_id = uuid.UUID("00000000-0000-0000-0000-000000000000")

        assert repository.get_by_id(missing_id) is None

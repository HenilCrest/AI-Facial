"""Constraint tests for uploaded_images (TASK-2.5, DATABASE.md §5.3)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


def _valid_kwargs(user_id: object) -> dict[str, object]:
    return {
        "user_id": user_id,
        "storage_reference": "images/abc123.jpg",
        "mime_type": "image/jpeg",
        "file_size_bytes": 1024,
    }


def test_valid_image_persists_with_default_status(db_session: Session) -> None:
    user = _make_user(db_session)
    image = UploadedImage(**_valid_kwargs(user.id))
    db_session.add(image)
    db_session.flush()

    assert image.validation_status == "pending"
    assert image.rejection_reason is None


def test_zero_file_size_rejected(db_session: Session) -> None:
    user = _make_user(db_session)
    kwargs = _valid_kwargs(user.id)
    kwargs["file_size_bytes"] = 0
    db_session.add(UploadedImage(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_negative_file_size_rejected(db_session: Session) -> None:
    user = _make_user(db_session)
    kwargs = _valid_kwargs(user.id)
    kwargs["file_size_bytes"] = -5
    db_session.add(UploadedImage(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_validation_status_rejected(db_session: Session) -> None:
    user = _make_user(db_session)
    kwargs = _valid_kwargs(user.id)
    kwargs["validation_status"] = "not_a_real_status"
    db_session.add(UploadedImage(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_empty_storage_reference_rejected(db_session: Session) -> None:
    user = _make_user(db_session)
    kwargs = _valid_kwargs(user.id)
    kwargs["storage_reference"] = ""
    db_session.add(UploadedImage(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()

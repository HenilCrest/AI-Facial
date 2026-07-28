"""Unit tests for the upload orchestration service (TASK-7.5)."""

import uuid
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.modules.upload.service import UploadService
from tests.modules.upload.conftest import make_image_bytes


def _service() -> tuple[UploadService, MagicMock, MagicMock]:
    repository = MagicMock()
    storage = MagicMock()
    storage.save.return_value = "images/user/token.jpg"
    return UploadService(repository, storage), repository, storage


class TestUploadImage:
    def test_valid_image_is_stored_and_persisted_as_valid(self) -> None:
        service, repository, storage = _service()
        user_id = uuid.uuid4()
        data = make_image_bytes(400, 400, "JPEG")

        service.upload_image(user_id, data, "image/jpeg")

        storage.save.assert_called_once()
        assert storage.save.call_args.args[0] == user_id
        repository.create.assert_called_once()
        kwargs = repository.create.call_args.kwargs
        assert kwargs["validation_status"] == "valid"
        assert kwargs["rejection_reason"] is None

    def test_too_small_image_is_stored_and_persisted_as_rejected(self) -> None:
        service, repository, _storage = _service()
        data = make_image_bytes(10, 10, "JPEG")

        service.upload_image(uuid.uuid4(), data, "image/jpeg")

        kwargs = repository.create.call_args.kwargs
        assert kwargs["validation_status"] == "rejected"
        assert kwargs["rejection_reason"] is not None

    def test_unreadable_file_raises_before_touching_storage_or_repository(self) -> None:
        service, repository, storage = _service()

        with pytest.raises(ValidationError):
            service.upload_image(uuid.uuid4(), b"garbage", "image/jpeg")

        storage.save.assert_not_called()
        repository.create.assert_not_called()


class TestGetImage:
    def test_owner_can_fetch_their_image(self) -> None:
        service, repository, _storage = _service()
        user_id = uuid.uuid4()
        image_id = uuid.uuid4()
        repository.get_by_id.return_value = MagicMock(id=image_id, user_id=user_id)

        result = service.get_image(user_id, image_id)

        assert result.id == image_id

    def test_missing_image_raises_not_found(self) -> None:
        service, repository, _storage = _service()
        repository.get_by_id.return_value = None

        with pytest.raises(NotFoundError):
            service.get_image(uuid.uuid4(), uuid.uuid4())

    def test_non_owner_raises_forbidden(self) -> None:
        service, repository, _storage = _service()
        image_id = uuid.uuid4()
        repository.get_by_id.return_value = MagicMock(id=image_id, user_id=uuid.uuid4())

        with pytest.raises(ForbiddenError):
            service.get_image(uuid.uuid4(), image_id)

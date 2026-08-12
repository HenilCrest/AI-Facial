"""Unit tests for the upload orchestration service (TASK-7.5)."""

import uuid
from unittest.mock import MagicMock, patch

import pytest

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.modules.upload.guideline_checks import GuidelineCheck, GuidelineEvaluation
from app.modules.upload.service import UploadService
from tests.modules.upload.conftest import make_image_bytes


def _all_pass_evaluation() -> GuidelineEvaluation:
    return GuidelineEvaluation(
        checks=tuple(
            GuidelineCheck(id=item_id, passed=True, message=None)
            for item_id in (
                "facing",
                "lighting",
                "framing",
                "clear",
                "expression",
                "distance",
            )
        ),
        rejection_reason=None,
    )


def _service() -> tuple[UploadService, MagicMock, MagicMock]:
    repository = MagicMock()
    storage = MagicMock()
    storage.save.return_value = "images/user/token.jpg"
    return UploadService(repository, storage), repository, storage


class TestUploadImage:
    @patch(
        "app.modules.upload.service.evaluate_photo_guidelines",
        return_value=_all_pass_evaluation(),
    )
    def test_valid_image_is_stored_and_persisted_as_valid(
        self, _mock_guidelines: MagicMock
    ) -> None:
        service, repository, storage = _service()
        user_id = uuid.uuid4()
        data = make_image_bytes(400, 400, "JPEG")

        result = service.upload_image(user_id, data, "image/jpeg")

        storage.save.assert_called_once()
        assert storage.save.call_args.args[0] == user_id
        repository.create.assert_called_once()
        kwargs = repository.create.call_args.kwargs
        assert kwargs["validation_status"] == "valid"
        assert kwargs["rejection_reason"] is None
        assert kwargs["storage_reference"] == "images/user/token.jpg"
        assert all(check.passed for check in result.guideline_checks)

    def test_too_small_image_raises_without_storage_or_db(self) -> None:
        service, repository, storage = _service()
        data = make_image_bytes(10, 10, "JPEG")

        with pytest.raises(ValidationError) as exc_info:
            service.upload_image(uuid.uuid4(), data, "image/jpeg")

        storage.save.assert_not_called()
        repository.create.assert_not_called()
        assert exc_info.value.message
        assert exc_info.value.errors
        assert all(error["code"] == "guideline_failed" for error in exc_info.value.errors)

    @patch(
        "app.modules.upload.service.evaluate_photo_guidelines",
        return_value=GuidelineEvaluation(
            checks=(GuidelineCheck("facing", False, "No face detected in the uploaded image."),),
            rejection_reason="No face detected in the uploaded image.",
        ),
    )
    def test_guideline_failure_raises_without_storage_or_db(
        self, _mock_guidelines: MagicMock
    ) -> None:
        service, repository, storage = _service()
        data = make_image_bytes(400, 400, "JPEG")

        with pytest.raises(ValidationError) as exc_info:
            service.upload_image(uuid.uuid4(), data, "image/jpeg")

        storage.save.assert_not_called()
        repository.create.assert_not_called()
        assert "No face detected" in exc_info.value.message
        assert exc_info.value.errors[0]["field"] == "facing"
        assert exc_info.value.errors[0]["code"] == "guideline_failed"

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

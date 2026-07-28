"""Unit tests for upload module schemas (TASK-7.3)."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

from app.modules.upload.schemas import UploadedImageCreatedSchema, UploadedImageStatusSchema


class TestUploadedImageCreatedSchema:
    def test_serializes_a_valid_image(self) -> None:
        row = SimpleNamespace(
            id=uuid.uuid4(),
            validation_status="valid",
            mime_type="image/jpeg",
            file_size_bytes=2048,
            created_at=datetime.now(UTC),
        )

        schema = UploadedImageCreatedSchema.model_validate(row)
        dumped = schema.model_dump(mode="json")

        assert dumped["validation_status"] == "valid"
        assert dumped["mime_type"] == "image/jpeg"
        assert dumped["file_size_bytes"] == 2048


class TestUploadedImageStatusSchema:
    def test_serializes_a_valid_status_without_rejection_reason(self) -> None:
        row = SimpleNamespace(id=uuid.uuid4(), validation_status="valid", rejection_reason=None)

        dumped = UploadedImageStatusSchema.model_validate(row).model_dump(mode="json")

        assert dumped["validation_status"] == "valid"
        assert dumped["rejection_reason"] is None

    def test_serializes_a_rejected_status_with_reason(self) -> None:
        row = SimpleNamespace(
            id=uuid.uuid4(),
            validation_status="rejected",
            rejection_reason="Image is too small to analyze.",
        )

        dumped = UploadedImageStatusSchema.model_validate(row).model_dump(mode="json")

        assert dumped["validation_status"] == "rejected"
        assert dumped["rejection_reason"] == "Image is too small to analyze."

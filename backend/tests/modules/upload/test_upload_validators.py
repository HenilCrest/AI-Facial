"""Unit tests for image validation (TASK-7.2)."""

import io

import pytest
from PIL import Image

from app.core.exceptions import PayloadTooLargeError, UnsupportedMediaTypeError, ValidationError
from app.modules.upload.validators import (
    MAX_UPLOAD_SIZE_BYTES,
    MIN_IMAGE_DIMENSION_PX,
    check_content_sanity,
    strip_exif,
    validate_upload,
)
from tests.modules.upload.conftest import make_image_bytes


class TestValidateUpload:
    def test_valid_jpeg_is_accepted_and_decoded(self) -> None:
        data = make_image_bytes(400, 400, "JPEG")

        image = validate_upload(data, "image/jpeg")

        assert image.size == (400, 400)

    def test_valid_png_is_accepted(self) -> None:
        data = make_image_bytes(300, 300, "PNG")

        image = validate_upload(data, "image/png")

        assert image.format == "PNG"

    def test_empty_file_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            validate_upload(b"", "image/jpeg")

    def test_oversized_file_raises_payload_too_large(self) -> None:
        data = b"a" * (MAX_UPLOAD_SIZE_BYTES + 1)

        with pytest.raises(PayloadTooLargeError):
            validate_upload(data, "image/jpeg")

    def test_unsupported_mime_type_raises_unsupported_media_type(self) -> None:
        data = make_image_bytes(300, 300, "JPEG")

        with pytest.raises(UnsupportedMediaTypeError):
            validate_upload(data, "image/gif")

    def test_unreadable_bytes_raise_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            validate_upload(b"not-a-real-image", "image/jpeg")

    def test_mismatched_declared_type_raises_unsupported_media_type(self) -> None:
        """A PNG renamed/declared as JPEG should be rejected, not trusted."""
        data = make_image_bytes(300, 300, "PNG")

        with pytest.raises(UnsupportedMediaTypeError):
            validate_upload(data, "image/jpeg")


class TestCheckContentSanity:
    def test_adequately_sized_image_passes(self) -> None:
        image = Image.new("RGB", (MIN_IMAGE_DIMENSION_PX, MIN_IMAGE_DIMENSION_PX))

        assert check_content_sanity(image) is None

    def test_too_small_image_is_rejected_with_a_reason(self) -> None:
        image = Image.new("RGB", (10, 10))

        reason = check_content_sanity(image)

        assert reason is not None
        assert "too small" in reason.lower()


class TestStripExif:
    def test_exif_metadata_is_removed(self) -> None:
        data = make_image_bytes(300, 300, "JPEG", with_exif=True)
        image = Image.open(io.BytesIO(data))
        assert image.getexif()  # sanity: fixture actually carries EXIF

        cleaned = strip_exif(image, "image/jpeg")

        cleaned_image = Image.open(io.BytesIO(cleaned))
        assert not cleaned_image.getexif()

    def test_stripped_image_remains_valid_and_same_size(self) -> None:
        data = make_image_bytes(300, 200, "PNG", with_exif=False)
        image = Image.open(io.BytesIO(data))

        cleaned = strip_exif(image, "image/png")

        cleaned_image = Image.open(io.BytesIO(cleaned))
        assert cleaned_image.size == (300, 200)
        assert cleaned_image.format == "PNG"

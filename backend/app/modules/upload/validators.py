"""Server-side file-type/size/content validation (TASK-7.2, Open Items #4/#5).

Runs before persistence, per `ARCHITECTURE.md` §4.4/§9 and `API_SPEC.md`
§8.4. Two tiers, matching the API contract's split between an outright
request rejection and a persisted-but-rejected outcome:

1. `validate_upload` — cheap, pre-decode gates (empty/oversized file,
   unsupported MIME type, undecodable bytes). Failure here means no
   `uploaded_images` row is created at all — the `413`/`415`/`422`
   "outright" rejections in `API_SPEC.md` §8.4.
2. `check_content_sanity` — a lightweight, deterministic sanity check on an
   already-decoded image (minimum dimensions). Failure here still produces
   a persisted row with `validation_status = 'rejected'` (`DATABASE.md`
   §5.3) — real face detection is MediaPipe's job (`ARCHITECTURE.md` §4.5,
   Phase 8/TASK-8.2), deliberately not duplicated here per the
   deterministic-CV-is-a-separate-module rule (`CLAUDE.md` §6).

Format/size defaults below are conservative, documented placeholders
pending client confirmation (Open Item #5, `TASKS.md` TASK-7.2/TASK-13.1)
— not final.
"""

import io

from PIL import Image, UnidentifiedImageError

from app.core.exceptions import PayloadTooLargeError, UnsupportedMediaTypeError, ValidationError

ALLOWED_MIME_TYPES: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}

_PILLOW_FORMAT_BY_MIME_TYPE: dict[str, str] = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
}
_MIME_TYPE_BY_PILLOW_FORMAT = {v: k for k, v in _PILLOW_FORMAT_BY_MIME_TYPE.items()}

MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB — conservative default, pending confirmation.
MIN_IMAGE_DIMENSION_PX = 200  # Below this, an image can't plausibly hold an analyzable face.


def validate_upload(data: bytes, declared_mime_type: str) -> Image.Image:
    """Run the pre-persistence gate checks and return the decoded image.

    Args:
        data: The raw uploaded file bytes.
        declared_mime_type: The client-declared `Content-Type` of the file part.

    Returns:
        The successfully decoded Pillow image.

    Raises:
        ValidationError: `data` is empty, or is not a readable image (`422`).
        PayloadTooLargeError: `data` exceeds `MAX_UPLOAD_SIZE_BYTES` (`413`).
        UnsupportedMediaTypeError: `declared_mime_type` isn't accepted, or the
            decoded image's real format doesn't match it (`415`).
    """
    if not data:
        raise ValidationError("The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_SIZE_BYTES:
        raise PayloadTooLargeError()
    if declared_mime_type not in ALLOWED_MIME_TYPES:
        raise UnsupportedMediaTypeError(f"'{declared_mime_type}' is not a supported image format.")

    try:
        Image.open(io.BytesIO(data)).verify()
        # Pillow tears down the parsed image on verify(); a fresh decode is
        # required before the image can actually be used (Pillow docs).
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError("The uploaded file could not be read as an image.") from exc

    if _MIME_TYPE_BY_PILLOW_FORMAT.get(image.format or "") != declared_mime_type:
        raise UnsupportedMediaTypeError(
            "The file's actual content does not match its declared image type."
        )

    return image


def check_content_sanity(image: Image.Image) -> str | None:
    """Return a rejection reason if `image` fails the basic sanity check, else `None`."""
    width, height = image.size
    if width < MIN_IMAGE_DIMENSION_PX or height < MIN_IMAGE_DIMENSION_PX:
        return (
            f"Image is too small to analyze — minimum {MIN_IMAGE_DIMENSION_PX}x"
            f"{MIN_IMAGE_DIMENSION_PX} pixels required."
        )
    return None


def strip_exif(image: Image.Image, mime_type: str) -> bytes:
    """Re-encode `image` without EXIF/GPS metadata (`ARCHITECTURE.md` §9).

    Args:
        image: The decoded, already-validated image.
        mime_type: One of `ALLOWED_MIME_TYPES`, selecting the re-encode format.

    Returns:
        The re-encoded image bytes, stripped of all metadata.
    """
    pillow_format = _PILLOW_FORMAT_BY_MIME_TYPE[mime_type]
    # JPEG has no alpha channel; PNG/WEBP already support the source mode.
    save_image = image.convert("RGB") if pillow_format == "JPEG" else image

    output = io.BytesIO()
    save_image.save(output, format=pillow_format)
    return output.getvalue()

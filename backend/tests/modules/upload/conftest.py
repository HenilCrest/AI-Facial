"""Shared test helpers for the upload module's tests."""

import io

from PIL import Image


def make_image_bytes(
    width: int = 400,
    height: int = 400,
    fmt: str = "JPEG",
    with_exif: bool = False,
    color: tuple[int, int, int] = (120, 140, 160),
) -> bytes:
    """Return in-memory encoded image bytes for use as upload test fixtures."""
    image = Image.new("RGB", (width, height), color=color)
    output = io.BytesIO()
    if with_exif:
        exif = image.getexif()
        exif[0x0110] = "Test Camera Model"  # Model tag
        image.save(output, format=fmt, exif=exif)
    else:
        image.save(output, format=fmt)
    return output.getvalue()


MIME_TYPE_BY_FORMAT = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}

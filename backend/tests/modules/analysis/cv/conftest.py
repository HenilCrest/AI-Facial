"""Shared image fixtures for the CV module's tests.

Uses procedurally-drawn synthetic faces rather than a real photograph —
verified empirically to be detected by MediaPipe's FaceLandmarker just
like a real portrait, while avoiding any real person's likeness in a
codebase whose whole subject is sensitive facial-analysis data
(`CLAUDE.md` §14).
"""

import io

import numpy as np
from PIL import Image, ImageDraw


def _draw_face(draw: ImageDraw.ImageDraw, cx: int, cy: int) -> None:
    draw.ellipse([cx - 100, cy - 130, cx + 100, cy + 130], fill=(230, 200, 180))
    draw.ellipse([cx - 60, cy - 30, cx - 20, cy], fill=(255, 255, 255), outline=(0, 0, 0))
    draw.ellipse([cx + 20, cy - 30, cx + 60, cy], fill=(255, 255, 255), outline=(0, 0, 0))
    draw.ellipse([cx - 45, cy - 20, cx - 35, cy - 10], fill=(30, 30, 30))
    draw.ellipse([cx + 35, cy - 20, cx + 45, cy - 10], fill=(30, 30, 30))
    draw.line([cx - 65, cy - 45, cx - 15, cy - 50], fill=(80, 50, 30), width=5)
    draw.line([cx + 15, cy - 50, cx + 65, cy - 45], fill=(80, 50, 30), width=5)
    draw.line([cx, cy - 10, cx - 10, cy + 40], fill=(180, 140, 120), width=4)
    draw.line([cx - 10, cy + 40, cx + 10, cy + 40], fill=(180, 140, 120), width=4)
    draw.arc([cx - 40, cy + 50, cx + 40, cy + 90], start=0, end=180, fill=(150, 60, 60), width=6)


def _encode(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


def make_synthetic_face_bytes(size: int = 400) -> bytes:
    """A single procedurally-drawn face, reliably detected as exactly one face."""
    image = Image.new("RGB", (size, size), (200, 180, 160))
    _draw_face(ImageDraw.Draw(image), size // 2, size // 2)
    return _encode(image)


def make_blank_image_bytes(size: int = 300) -> bytes:
    """A featureless image with no detectable face."""
    return _encode(Image.new("RGB", (size, size), (128, 128, 128)))


def make_noise_image_bytes(size: int = 300) -> bytes:
    """Random noise — another no-detectable-face case, distinct from a flat blank."""
    array = (np.random.default_rng(seed=0).random((size, size, 3)) * 255).astype("uint8")
    return _encode(Image.fromarray(array))


def make_multi_face_image_bytes(width: int = 800, height: int = 400) -> bytes:
    """Two procedurally-drawn faces side by side, for the multiple-faces edge case."""
    image = Image.new("RGB", (width, height), (200, 180, 160))
    draw = ImageDraw.Draw(image)
    _draw_face(draw, width // 4, height // 2)
    _draw_face(draw, 3 * width // 4, height // 2)
    return _encode(image)


def make_corrupted_image_bytes() -> bytes:
    """Not a real image at all — the "corrupted/unreadable" CV failure case."""
    return b"this is not a real image file"

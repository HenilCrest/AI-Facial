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


def make_synthetic_face_bytes(size: int = 400, marker_index: int | None = None) -> bytes:
    """A single procedurally-drawn face, reliably detected as exactly one face.

    `marker_index` defaults to `None` (no marker) so every existing caller
    is unaffected — pass a distinct small integer when a test needs several
    *perceptually distinguishable* synthetic faces (e.g. to avoid tripping
    the cross-slot duplicate-photo check in `capture/pose_validation.py`,
    which several calls with identical defaults would otherwise trip, being
    byte-for-byte identical). Stamps a solid white marker block at a
    position derived from `marker_index`, well outside the face region,
    near the image's bottom edge. White, specifically — verified
    empirically (not just plausible-sounding): this fixture's background
    is already close to the whole image's own mean brightness that
    `_compute_average_hash` thresholds against, so a *black* marker mostly
    lands on the same "below mean" side the background already voted for
    and barely moves the hash at all, while a white one reliably flips
    every cell it covers to "above mean" — pairwise Hamming distance across
    all 7 marker positions measured >=12 (well past `duplicate_hash_max_distance`'s
    default of 8) for white, vs. 0-2 for black.
    """
    image = Image.new("RGB", (size, size), (200, 180, 160))
    cx = cy = size // 2
    _draw_face(ImageDraw.Draw(image), cx, cy)
    if marker_index is not None:
        # `_draw_face`'s bounding box is always [cx-100, cy-130, cx+100,
        # cy+130] — a strip pinned to the image's bottom edge (below
        # cy+130, for size >= 400) never overlaps it. Each `marker_index`
        # gets its own non-overlapping slot along that strip, large enough
        # (relative to `_compute_average_hash`'s 16x16 downsampling) to
        # reliably flip several hash bits — a small marker could downsample
        # away almost entirely and fail to move the hash at all.
        draw = ImageDraw.Draw(image)
        strip_top = min(cy + 132, size - 10)
        spacing = max((size - 4) // 7, 16)
        slot_width = max(spacing - 4, 12)
        x0 = marker_index * spacing
        draw.rectangle([x0, strip_top, x0 + slot_width, size - 2], fill=(255, 255, 255))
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

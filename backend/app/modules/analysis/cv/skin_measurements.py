"""Skin left/right tone & texture symmetry (P2-SCORE-SKIN-001, explicit
product direction, 2026-08-10 session — see `scoring_config.py`'s
docstring for the same override-with-explicit-instruction posture that
added `skin` here).

Skin has no natural landmark-geometry measurement the way jaw/eyes do —
MediaPipe's Face Mesh gives point *positions*, not pixel color/texture,
and "how good/clear is this skin" has no defensible ideal to score
against (exactly the excluded golden-ratio/beauty-score framing,
`PHASE2_REQUIREMENTS_ANALYSIS.md` §11). What *can* be measured without
inventing a reference is the same self-referential principle every other
Phase 2 metric already uses, applied to pixels instead of landmark
distances: how closely this face's own left-cheek skin matches its own
right-cheek skin, in tone and in texture. A 100 here means "consistent
left to right," not "flawless" — someone with even, uniform redness or
texture across their *whole* face can still score highly, since nothing
here compares against an absolute standard.

Every "scale" a raw pixel difference is divided by (to bound it into
[0, 1]) is derived from the same photo's own two sampled regions —
never a fixed constant standing in for "typical"/"ideal" skin — mirroring
`opencv_service._symmetry_score`'s use of the face's own width as its
normalizing scale.
"""

import io

import numpy as np
from PIL import Image, UnidentifiedImageError

from app.modules.analysis.cv.mediapipe_service import FaceLandmarks
from app.modules.analysis.cv.opencv_service import LANDMARK_INDICES

_EPSILON = 1e-6
#: Minimum sampled region size (in pixels, each dimension) below which a
#: region is treated as too small to trust — guards against a degenerate
#: crop (landmarks collapsed/near-collapsed) silently producing a
#: near-meaningless mean/std over a handful of pixels.
_MIN_REGION_DIMENSION = 6


class SkinMeasurementError(Exception):
    """The image couldn't be decoded, or a cheek region collapsed to too
    small/degenerate an area to sample responsibly.

    Callers (`cv/phase2_extraction.py`) treat this exactly like any other
    per-pose extraction failure — the pose's *other* measurements are
    unaffected, and this signal is simply absent, never a fabricated value.
    """


def _point_px(landmarks: FaceLandmarks, index: int, width: int, height: int) -> tuple[float, float]:
    point = landmarks.points[index]
    return point.x * width, point.y * height


def _cheek_region_bounds(
    landmarks: FaceLandmarks, width: int, height: int, side: str
) -> tuple[int, int, int, int]:
    """The same cheek-region landmarks `report/pdf_generator.py`'s Additional
    Evidence crop already uses for "cheeks" (face edge, eye outer corner,
    mouth corner), narrowed to one side and bounded on its inner edge by
    the nose ala — no new landmark detection, only a different combination
    of the same already-audited points (`opencv_service.LANDMARK_INDICES`).
    """
    suffix = "a" if side == "a" else "b"
    edge_x, _ = _point_px(landmarks, LANDMARK_INDICES[f"face_edge_{suffix}"], width, height)
    inner_x, _ = _point_px(landmarks, LANDMARK_INDICES[f"nose_alar_{suffix}"], width, height)
    _, top_y = _point_px(landmarks, LANDMARK_INDICES[f"eye_{suffix}_outer"], width, height)
    _, bottom_y = _point_px(landmarks, LANDMARK_INDICES[f"mouth_corner_{suffix}"], width, height)

    left, right = sorted((edge_x, inner_x))
    top, bottom = sorted((top_y, bottom_y))
    return int(round(left)), int(round(top)), int(round(right)), int(round(bottom))


def _sample_region(pixels: np.ndarray, bounds: tuple[int, int, int, int]) -> np.ndarray:
    left, top, right, bottom = bounds
    height, width = pixels.shape[0], pixels.shape[1]
    left, top = max(0, left), max(0, top)
    right, bottom = min(width, right), min(height, bottom)
    if right - left < _MIN_REGION_DIMENSION or bottom - top < _MIN_REGION_DIMENSION:
        raise SkinMeasurementError(
            f"Cheek region too small to sample: bounds={bounds}, image={width}x{height}"
        )
    return pixels[top:bottom, left:right]


def _bilateral_ratio(diff: float, scale: float) -> float:
    """Same shape as every other Phase 2 bilateral metric: 1.0 minus the
    difference expressed as a fraction of a self-derived scale, clamped
    to `[0, 1]`."""
    if scale <= _EPSILON:
        return 1.0
    return max(0.0, min(1.0, 1.0 - diff / scale))


def compute_skin_symmetry(image_bytes: bytes, landmarks: FaceLandmarks) -> float:
    """Left/right cheek tone-and-texture consistency, bounded `[0, 1]`
    (1.0 = perfectly consistent left to right).

    Args:
        image_bytes: The same raw pose image bytes `detect_landmarks` was
            already run against for `landmarks` (`FRONT_FACE` only — see
            `cv/phase2_extraction.py`).
        landmarks: Already-detected landmarks for `image_bytes`.

    Raises:
        SkinMeasurementError: `image_bytes` isn't decodable, or a cheek
            region's landmarks collapsed to too small an area to sample.
    """
    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise SkinMeasurementError(f"Could not decode image for skin sampling: {exc}") from exc

    width, height = image.size
    pixels = np.asarray(image, dtype=np.float64)

    region_a = _sample_region(pixels, _cheek_region_bounds(landmarks, width, height, "a"))
    region_b = _sample_region(pixels, _cheek_region_bounds(landmarks, width, height, "b"))

    flat_a = region_a.reshape(-1, 3)
    flat_b = region_b.reshape(-1, 3)
    pooled = np.concatenate([flat_a, flat_b], axis=0)

    # Tone: mean RGB per region, compared as a Euclidean distance; scaled
    # by the pooled regions' own color spread (how much tone naturally
    # varies across these two samples in this photo/lighting) rather than
    # a fixed "typical" color-difference constant.
    tone_diff = float(np.linalg.norm(flat_a.mean(axis=0) - flat_b.mean(axis=0)))
    tone_scale = float(np.linalg.norm(pooled.std(axis=0)))
    tone_score = _bilateral_ratio(tone_diff, tone_scale)

    # Texture: standard deviation of grayscale intensity per region (a
    # standard roughness/blemish-density proxy) — scaled by the mean of
    # the two regions' own texture level, since a fixed pixel-value
    # constant would mean different things on a smooth vs. a busy photo.
    gray_a = flat_a.mean(axis=1)
    gray_b = flat_b.mean(axis=1)
    texture_a, texture_b = float(gray_a.std()), float(gray_b.std())
    texture_diff = abs(texture_a - texture_b)
    texture_scale = (texture_a + texture_b) / 2.0
    texture_score = _bilateral_ratio(texture_diff, texture_scale)

    return max(0.0, min(1.0, (tone_score + texture_score) / 2.0))

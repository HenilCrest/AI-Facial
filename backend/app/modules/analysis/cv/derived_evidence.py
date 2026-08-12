"""Per-feature crop + annotation-overlay generation (P2-DERIV-001, P2-DERIV-002).

`PHASE2_ARCHITECTURE.md` §13: "Exact crop coordinates, annotation
algorithms, and visual style are not defined here — those belong to the CV
implementation" — this module is that implementation, deliberately
self-contained (it does not import `report/image_crops.py`, Phase 1's
analogous single-photo crop logic) so the CV module keeps its existing
one-way dependency direction (Report depends on CV, never the reverse).

Deterministic only, same posture as every other module in this package
(`CLAUDE.md` §6) — no LLM involvement, and never raises: a per-feature
crop/annotation failure (no face detected, degenerate geometry, missing
pose bytes) simply omits that feature's result, exactly like
`report/image_crops.py`'s established graceful-degradation pattern for
the same class of failure.
"""

import io
from dataclasses import dataclass

from PIL import Image, ImageDraw, UnidentifiedImageError

from app.core.report_features import REPORT_FEATURES
from app.modules.analysis.cv.mediapipe_service import CVError, FaceLandmarks, detect_landmarks
from app.modules.analysis.cv.opencv_service import LANDMARK_INDICES
from app.modules.analysis.pose_routing import get_relevant_poses

# REPORT_DESIGN_SPEC.md §3.8/§10: annotation overlays use "a single
# consistent accent color across the whole report". A dedicated color for
# this specific context — not `report/pdf_generator.py::_ACCENT` (the
# report's page/text brand accent, a warm tan that reads fine on the
# report's off-white page background but was reported as hard to see
# against a face photo's own warm skin/hair tones) — a vivid cyan sits at
# the opposite end of the color wheel from skin tones, maximizing contrast
# so the overlay reads clearly regardless of the subject's skin/hair color,
# while still being one single, consistent color everywhere it's used
# (never a second color introduced for a different marker/line).
ANNOTATION_ACCENT_COLOR = (0x00, 0xB4, 0xD8)

# Landmark points (`opencv_service.LANDMARK_INDICES` keys) that anchor each
# feature's crop/annotation region. A smaller, independent point set from
# `report/image_crops.py`'s — P2-DERIV-001's acceptance criteria only
# require *a* valid generated asset, not a specific algorithm ("exact crop
# coordinates/algorithm are implementation detail, not fixed upstream").
_FEATURE_LANDMARK_KEYS: dict[str, tuple[str, ...]] = {
    "hair": ("face_edge_a", "face_edge_b", "forehead_top"),
    "brows": ("eyebrow_a_top", "eyebrow_b_top", "eye_a_outer", "eye_b_outer"),
    "eyes": (
        "eye_a_outer",
        "eye_a_inner",
        "eye_b_outer",
        "eye_b_inner",
        "eyebrow_a_top",
        "eyebrow_b_top",
    ),
    "nose": ("nose_bridge_top", "nose_tip", "nose_alar_a", "nose_alar_b"),
    "cheeks": (
        "face_edge_a",
        "face_edge_b",
        "eye_a_outer",
        "eye_b_outer",
        "mouth_corner_a",
        "mouth_corner_b",
    ),
    "jaw": ("jaw_a", "jaw_b", "mouth_corner_a", "mouth_corner_b", "chin_bottom"),
    "lips": ("mouth_corner_a", "mouth_corner_b", "upper_lip_top", "lower_lip_bottom"),
    "chin": ("chin_width_a", "chin_width_b", "chin_bottom", "lower_lip_bottom"),
    "skin": ("face_edge_a", "face_edge_b", "forehead_top", "chin_bottom"),
    "neck": ("jaw_a", "jaw_b", "chin_bottom"),
    "ears": (
        "face_edge_a",
        "face_edge_b",
        "eyebrow_a_top",
        "eyebrow_b_top",
        "nose_alar_a",
        "nose_alar_b",
    ),
}

assert set(_FEATURE_LANDMARK_KEYS) == set(REPORT_FEATURES)


@dataclass(frozen=True)
class _Box:
    """A bounding box in normalized ([0, 1]-relative to image size) coordinates."""

    left: float
    top: float
    right: float
    bottom: float


@dataclass(frozen=True)
class DerivedEvidenceResult:
    """One feature's generated evidence — either half may be `None` on failure."""

    crop: bytes | None
    annotation: bytes | None


def _xy(landmarks: FaceLandmarks, key: str) -> tuple[float, float]:
    point = landmarks.points[LANDMARK_INDICES[key]]
    return point.x, point.y


def _clamp_unit(box: _Box) -> _Box:
    return _Box(
        left=max(0.0, box.left),
        top=max(0.0, box.top),
        right=min(1.0, box.right),
        bottom=min(1.0, box.bottom),
    )


def _feature_box(landmarks: FaceLandmarks, feature: str) -> _Box | None:
    """Compute `feature`'s normalized crop region from `landmarks`.

    Returns `None` only if the underlying landmark geometry is degenerate
    (a zero-area face reference frame) — never raises.
    """
    keys = _FEATURE_LANDMARK_KEYS.get(feature)
    if not keys:
        return None
    points = [_xy(landmarks, key) for key in keys]

    face_left, _ = _xy(landmarks, "face_edge_a")
    face_right, _ = _xy(landmarks, "face_edge_b")
    face_width = abs(face_right - face_left)
    _, face_top = _xy(landmarks, "forehead_top")
    _, face_bottom = _xy(landmarks, "chin_bottom")
    face_height = abs(face_bottom - face_top)
    if face_width <= 1e-6 or face_height <= 1e-6:
        return None

    pad_x = face_width * 0.12
    pad_y = face_height * 0.08
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    box = _Box(
        left=min(xs) - pad_x, right=max(xs) + pad_x, top=min(ys) - pad_y, bottom=max(ys) + pad_y
    )

    # `hair`/`neck` extend beyond their anchor points — MediaPipe's Face
    # Mesh has no hairline/neck landmarks (module docstring's same coverage
    # limitation `report/image_crops.py` already documents for Phase 1),
    # so these two extrapolate from the trusted face-edge/forehead/chin
    # points rather than inventing a separate landmark index.
    if feature == "hair":
        box = _Box(
            left=box.left,
            right=box.right,
            top=box.top - face_height * 0.5,
            bottom=box.bottom,
        )
    elif feature == "neck":
        box = _Box(
            left=box.left,
            right=box.right,
            top=box.top,
            bottom=box.bottom + face_height * 0.4,
        )

    return _clamp_unit(box)


def _load_image(image_bytes: bytes) -> Image.Image | None:
    try:
        return Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError):
        return None


def _crop_region(image: Image.Image, box: _Box) -> Image.Image | None:
    width, height = image.size
    left, top = int(box.left * width), int(box.top * height)
    right, bottom = int(box.right * width), int(box.bottom * height)
    if right <= left or bottom <= top:
        return None
    return image.crop((left, top, right, bottom))


def _to_png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _annotate(
    cropped: Image.Image,
    box: _Box,
    full_size: tuple[int, int],
    points: list[tuple[float, float]],
) -> bytes:
    """Draw landmark points + one measurement line over `cropped`, in the
    single report-wide accent color (module docstring,
    `REPORT_DESIGN_SPEC.md` §3.8/§10 — a plain line, no directional
    arrowhead, so it reads only as "measurement span," never as a
    "pointer"/"correction" gesture). Stroke widths scale with the crop's
    own size rather than a fixed pixel value, so the overlay stays clearly
    visible now that crops render much larger in the PDF (`pdf_generator.py`
    evidence cards) instead of fading to a hairline on a big photo.
    """
    annotated = cropped.copy()
    draw = ImageDraw.Draw(annotated)
    crop_w, crop_h = annotated.size
    full_w, full_h = full_size
    left_px, top_px = box.left * full_w, box.top * full_h
    radius = max(3, min(crop_w, crop_h) // 32)
    line_width = max(3, min(crop_w, crop_h) // 90)

    local_points = [(px * full_w - left_px, py * full_h - top_px) for px, py in points]
    for lx, ly in local_points:
        draw.ellipse(
            (lx - radius, ly - radius, lx + radius, ly + radius),
            outline=ANNOTATION_ACCENT_COLOR,
            width=line_width,
        )
    if len(local_points) >= 2:
        draw.line([local_points[0], local_points[-1]], fill=ANNOTATION_ACCENT_COLOR, width=line_width)
    return _to_png_bytes(annotated)


def generate_derived_evidence(
    pose_bytes_by_type: dict[str, bytes],
) -> dict[str, DerivedEvidenceResult]:
    """P2-DERIV-001/002: generate a crop + annotation-overlay pair for every
    one of the eleven report features.

    Each feature is sourced from its primary routed pose
    (`pose_routing.get_relevant_poses(feature)[0]` — the routing table's
    first, most-relevant entry, e.g. `FRONT_FACE` for most features,
    `LEFT_PROFILE` for `ears`). Landmark detection runs at most once per
    distinct source pose image, shared between a feature's crop and its
    annotation (and across every other feature sourced from the same pose).

    Args:
        pose_bytes_by_type: `pose_type -> raw image bytes`, for however many
            of the seven poses are available (a missing pose here — not yet
            loaded, or its CV extraction already failed upstream — simply
            means every feature it's the primary source for gets `(None,
            None)`, never a raised exception).

    Returns:
        Every one of the eleven `REPORT_FEATURES` keys is always present.
        `DerivedEvidenceResult.crop`/`.annotation` are `None` on a
        per-feature failure (missing pose, no face detected, degenerate
        geometry) — the caller persists that as a `'failed'`
        `analysis_derived_assets` row rather than skipping it silently.
    """
    results: dict[str, DerivedEvidenceResult] = {}
    landmarks_cache: dict[str, FaceLandmarks | None] = {}
    images_cache: dict[str, Image.Image | None] = {}

    for feature in REPORT_FEATURES:
        primary_pose = get_relevant_poses(feature)[0]
        image_bytes = pose_bytes_by_type.get(primary_pose)
        if image_bytes is None:
            results[feature] = DerivedEvidenceResult(crop=None, annotation=None)
            continue

        if primary_pose not in landmarks_cache:
            try:
                landmarks_cache[primary_pose] = detect_landmarks(image_bytes)
            except CVError:
                landmarks_cache[primary_pose] = None
            images_cache[primary_pose] = _load_image(image_bytes)

        landmarks = landmarks_cache[primary_pose]
        image = images_cache.get(primary_pose)
        if landmarks is None or image is None:
            results[feature] = DerivedEvidenceResult(crop=None, annotation=None)
            continue

        box = _feature_box(landmarks, feature)
        cropped = _crop_region(image, box) if box is not None else None
        if cropped is None:
            results[feature] = DerivedEvidenceResult(crop=None, annotation=None)
            continue

        crop_bytes = _to_png_bytes(cropped)
        keys = _FEATURE_LANDMARK_KEYS.get(feature, ())
        points = [_xy(landmarks, key) for key in keys]
        annotation_bytes = _annotate(cropped, box, image.size, points)
        results[feature] = DerivedEvidenceResult(crop=crop_bytes, annotation=annotation_bytes)

    return results

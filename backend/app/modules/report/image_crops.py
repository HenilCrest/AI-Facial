"""Per-feature-area photo crops for the PDF report.

Crops the user's own uploaded photo into a small region for each of the 11
feature areas — an eye crop on the Eyes page, a lip crop on the Lips page,
and so on — so every feature section visually anchors its written analysis
to the actual part of the photo being discussed, per `REPORT_DESIGN_SPEC.md`
§7.6 ("relevant annotated image crop") and §10 ("Close-up... used only
where feature-level detail matters").

Landmark detection (`analysis/cv/mediapipe_service.py`) is purely
deterministic — the same photo always produces the same landmarks — so
this module re-runs it against the already-validated photo rather than
requiring `facial_analyses.measurements` to carry raw landmark
coordinates. Only the *derived ratios* are persisted there
(`opencv_service.py`'s module docstring); the raw points themselves are
discarded after the CV stage computes them. Re-detecting here keeps the
Phase 8 schema/contract completely untouched — no new column, no
migration, no change to what Phase 8 already persists.

**Coverage note (a real, documented limitation, not a hidden gap):**
MediaPipe's face mesh only covers the interior face — eyes, brows, nose,
lips, and the general face outline. It has no dedicated landmarks for
hair, ears, neck, cheeks, jaw, chin, or skin as distinct regions, and
ears in particular are rarely even visible in a frontal portrait. For
those seven areas this module derives an *approximate* region from the
nearest trusted face-mesh points (e.g. "hair" is extrapolated upward from
the forehead point). This is a defensible, clearly-labeled heuristic —
the same posture `opencv_service.py` already takes with its `face_shape`
classifier — not a validated segmentation, and is flagged here for the
same product/design sign-off `CLAUDE.md` §11 calls for.
"""

import io
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from app.modules.analysis.cv.mediapipe_service import CVError, FaceLandmarks, detect_landmarks
from app.modules.analysis.cv.opencv_service import LANDMARK_INDICES

# The 4 areas MediaPipe has real, dedicated landmarks for — every other
# key below is a geometric approximation built from these same points.
PRECISE_FEATURE_AREAS = frozenset({"eyes", "brows", "nose", "lips"})


@dataclass(frozen=True)
class _Box:
    """A bounding box in normalized ([0, 1]-relative to image size) coordinates."""

    left: float
    top: float
    right: float
    bottom: float


def _xy(landmarks: FaceLandmarks, key: str) -> tuple[float, float]:
    point = landmarks.points[LANDMARK_INDICES[key]]
    return point.x, point.y


def _bbox(*points: tuple[float, float], pad_x: float = 0.0, pad_y: float = 0.0) -> _Box:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return _Box(
        left=min(xs) - pad_x, right=max(xs) + pad_x, top=min(ys) - pad_y, bottom=max(ys) + pad_y
    )


def _clamp_unit(box: _Box) -> _Box:
    return _Box(
        left=max(0.0, box.left),
        top=max(0.0, box.top),
        right=min(1.0, box.right),
        bottom=min(1.0, box.bottom),
    )


def _feature_boxes(landmarks: FaceLandmarks) -> dict[str, _Box]:
    """Compute a normalized bounding box per feature area from `landmarks`."""
    face_left, _ = _xy(landmarks, "face_edge_a")
    face_right, _ = _xy(landmarks, "face_edge_b")
    face_width = abs(face_right - face_left)
    _, face_top = _xy(landmarks, "forehead_top")
    _, face_bottom = _xy(landmarks, "chin_bottom")
    face_height = abs(face_bottom - face_top)

    pad_x = face_width * 0.12
    pad_y = face_height * 0.08

    eye_a_outer = _xy(landmarks, "eye_a_outer")
    eye_b_outer = _xy(landmarks, "eye_b_outer")
    mouth_a = _xy(landmarks, "mouth_corner_a")
    mouth_b = _xy(landmarks, "mouth_corner_b")

    boxes: dict[str, _Box] = {}

    # Precise areas — built directly from MediaPipe's own semantic points.
    boxes["eyes"] = _bbox(
        eye_a_outer,
        _xy(landmarks, "eye_a_inner"),
        eye_b_outer,
        _xy(landmarks, "eye_b_inner"),
        _xy(landmarks, "eyebrow_a_top"),
        _xy(landmarks, "eyebrow_b_top"),
        pad_x=pad_x,
        pad_y=pad_y * 1.5,
    )
    boxes["brows"] = _bbox(
        _xy(landmarks, "eyebrow_a_top"),
        _xy(landmarks, "eyebrow_b_top"),
        eye_a_outer,
        eye_b_outer,
        pad_x=pad_x,
        pad_y=pad_y,
    )
    boxes["nose"] = _bbox(
        _xy(landmarks, "nose_bridge_top"),
        _xy(landmarks, "nose_tip"),
        _xy(landmarks, "nose_alar_a"),
        _xy(landmarks, "nose_alar_b"),
        pad_x=pad_x,
        pad_y=pad_y,
    )
    boxes["lips"] = _bbox(
        mouth_a,
        mouth_b,
        _xy(landmarks, "upper_lip_top"),
        _xy(landmarks, "lower_lip_bottom"),
        pad_x=pad_x,
        pad_y=pad_y,
    )

    # Approximate areas — derived from the same trusted points (module
    # docstring's coverage note), never a separately-guessed landmark index.
    boxes["jaw"] = _bbox(
        _xy(landmarks, "jaw_a"),
        _xy(landmarks, "jaw_b"),
        mouth_a,
        mouth_b,
        _xy(landmarks, "chin_bottom"),
        pad_x=pad_x * 0.5,
        pad_y=pad_y * 0.5,
    )
    boxes["chin"] = _bbox(
        _xy(landmarks, "chin_width_a"),
        _xy(landmarks, "chin_width_b"),
        _xy(landmarks, "chin_bottom"),
        _xy(landmarks, "lower_lip_bottom"),
        pad_x=pad_x * 0.5,
        pad_y=pad_y * 0.5,
    )

    eye_line_y = (eye_a_outer[1] + eye_b_outer[1]) / 2
    mouth_line_y = (mouth_a[1] + mouth_b[1]) / 2
    boxes["cheeks"] = _Box(
        left=face_left, right=face_right, top=eye_line_y, bottom=mouth_line_y
    )

    boxes["skin"] = _Box(
        left=face_left - pad_x,
        right=face_right + pad_x,
        top=face_top - pad_y,
        bottom=face_bottom + pad_y,
    )

    boxes["hair"] = _Box(
        left=face_left - pad_x,
        right=face_right + pad_x,
        top=face_top - face_height * 0.6,
        bottom=face_top + pad_y,
    )

    jaw_a_x, _ = _xy(landmarks, "jaw_a")
    jaw_b_x, _ = _xy(landmarks, "jaw_b")
    boxes["neck"] = _Box(
        left=min(jaw_a_x, jaw_b_x) - pad_x,
        right=max(jaw_a_x, jaw_b_x) + pad_x,
        top=face_bottom - pad_y,
        bottom=face_bottom + face_height * 0.5,
    )

    brow_a_y = _xy(landmarks, "eyebrow_a_top")[1]
    brow_b_y = _xy(landmarks, "eyebrow_b_top")[1]
    alar_a_y = _xy(landmarks, "nose_alar_a")[1]
    alar_b_y = _xy(landmarks, "nose_alar_b")[1]
    boxes["ears"] = _Box(
        left=face_left - face_width * 0.18,
        right=face_right + face_width * 0.18,
        top=min(brow_a_y, brow_b_y),
        bottom=max(alar_a_y, alar_b_y),
    )

    return {key: _clamp_unit(box) for key, box in boxes.items()}


def build_feature_crops(image_bytes: bytes) -> dict[str, bytes]:
    """Return a small PNG crop per feature area, keyed like `analysis_content`.

    Never raises — returns an empty dict if the photo can't be read or no
    single face can be detected in it, so a crop failure degrades the PDF
    (sections simply render without an image) rather than blocking
    generation entirely (`REPORT_TEMPLATE.md` §12's graceful-degradation
    rule, applied to this new image data the same as any other optional
    report field).

    Args:
        image_bytes: The user's original uploaded photo bytes (not a
            previously-generated report artifact).

    Returns:
        A mapping of feature-area key (e.g. `"eyes"`, `"lips"`) to PNG
        bytes for that area's crop. Keys with a degenerate (zero-area)
        box are omitted.
    """
    try:
        landmarks = detect_landmarks(image_bytes)
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (CVError, UnidentifiedImageError, OSError):
        return {}

    width, height = image.size
    boxes = _feature_boxes(landmarks)

    crops: dict[str, bytes] = {}
    for key, box in boxes.items():
        left = int(box.left * width)
        top = int(box.top * height)
        right = int(box.right * width)
        bottom = int(box.bottom * height)
        if right <= left or bottom <= top:
            continue
        cropped = image.crop((left, top, right, bottom))
        buffer = io.BytesIO()
        cropped.save(buffer, format="PNG")
        crops[key] = buffer.getvalue()
    return crops

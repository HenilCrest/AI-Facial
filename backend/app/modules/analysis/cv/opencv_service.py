"""Geometric measurement derivation from MediaPipe landmarks (TASK-8.3).

Purely deterministic — every ratio below is a fixed function of landmark
coordinates, no model inference happens here (that already ran in
`mediapipe_service.py`). `ARCHITECTURE.md` §4.5 calls for "image
preprocessing/normalization and geometric measurement"; normalization here
means every distance is expressed as a *ratio* (of face width or face
height) rather than an absolute pixel count, so measurements are
comparable across photos of any resolution or crop — OpenCV itself isn't
needed for this arithmetic (plain Euclidean distance), but the module is
named/placed per `TASKS.md`'s file layout for the OpenCV-attributed stage.

**Assumption, not specified by any source document:** the exact measurement
set and the `face_shape` heuristic below. No document defines *which*
geometric ratios or classification thresholds constitute "the structured
measurement set" — this module implements a defensible, commonly-used
facial-proportion set (interocular spacing, facial thirds, feature-to-face
ratios) as a reasonable placeholder, and `face_shape` is a simplified,
non-clinical heuristic. Flag for product/design sign-off, not a hidden
design decision (`CLAUDE.md` §11).
"""

import math
from typing import TypedDict

from app.modules.analysis.cv.mediapipe_service import FaceLandmarks, Landmark

# Landmark indices below are drawn directly from MediaPipe's own published
# semantic contours (`mediapipe.tasks.python.vision.FaceLandmarksConnections`),
# confirmed by inspecting each named connection set's member indices —
# not guessed. "Left"/"right" here follow MediaPipe's own naming and are
# only used to pair up mirrored points for width/symmetry ratios; this
# module never asserts anatomical laterality.
_FOREHEAD_TOP = 10
_CHIN_BOTTOM = 152
_FACE_EDGE_A = 234
_FACE_EDGE_B = 454
_JAW_A = 136
_JAW_B = 365
_CHIN_WIDTH_A = 149
_CHIN_WIDTH_B = 378

_EYE_A_OUTER = 33
_EYE_A_INNER = 133
_EYE_B_OUTER = 263
_EYE_B_INNER = 362

_EYEBROW_A_TOP = 105
_EYEBROW_B_TOP = 334

_NOSE_BRIDGE_TOP = 168
_NOSE_TIP = 1
_NOSE_ALAR_A = 48
_NOSE_ALAR_B = 278

_MOUTH_CORNER_A = 61
_MOUTH_CORNER_B = 291
_UPPER_LIP_TOP = 0
_UPPER_LIP_BOTTOM = 13
_LOWER_LIP_TOP = 14
_LOWER_LIP_BOTTOM = 17

# Mirrored landmark pairs used for the symmetry score.
_SYMMETRY_PAIRS = (
    (_EYE_A_OUTER, _EYE_B_OUTER),
    (_EYE_A_INNER, _EYE_B_INNER),
    (_EYEBROW_A_TOP, _EYEBROW_B_TOP),
    (_JAW_A, _JAW_B),
    (_NOSE_ALAR_A, _NOSE_ALAR_B),
    (_MOUTH_CORNER_A, _MOUTH_CORNER_B),
    (_CHIN_WIDTH_A, _CHIN_WIDTH_B),
    (_FACE_EDGE_A, _FACE_EDGE_B),
)

# Public re-export of the semantic indices above, so other modules that
# need raw landmark points (rather than the derived ratios below) can
# reuse the *same already-audited* indices instead of re-guessing/
# duplicating them and risking drift (`CLAUDE.md` §5 DRY). Current
# consumer: `report/image_crops.py`, which re-runs detection against the
# original photo to derive a per-feature-area crop for the PDF — the raw
# points themselves are never persisted (only the ratios in
# `FacialMeasurements` are), so this is the only way to get them back.
LANDMARK_INDICES: dict[str, int] = {
    "forehead_top": _FOREHEAD_TOP,
    "chin_bottom": _CHIN_BOTTOM,
    "face_edge_a": _FACE_EDGE_A,
    "face_edge_b": _FACE_EDGE_B,
    "jaw_a": _JAW_A,
    "jaw_b": _JAW_B,
    "chin_width_a": _CHIN_WIDTH_A,
    "chin_width_b": _CHIN_WIDTH_B,
    "eye_a_outer": _EYE_A_OUTER,
    "eye_a_inner": _EYE_A_INNER,
    "eye_b_outer": _EYE_B_OUTER,
    "eye_b_inner": _EYE_B_INNER,
    "eyebrow_a_top": _EYEBROW_A_TOP,
    "eyebrow_b_top": _EYEBROW_B_TOP,
    "nose_bridge_top": _NOSE_BRIDGE_TOP,
    "nose_tip": _NOSE_TIP,
    "nose_alar_a": _NOSE_ALAR_A,
    "nose_alar_b": _NOSE_ALAR_B,
    "mouth_corner_a": _MOUTH_CORNER_A,
    "mouth_corner_b": _MOUTH_CORNER_B,
    "upper_lip_top": _UPPER_LIP_TOP,
    "upper_lip_bottom": _UPPER_LIP_BOTTOM,
    "lower_lip_top": _LOWER_LIP_TOP,
    "lower_lip_bottom": _LOWER_LIP_BOTTOM,
}


class FacialThirds(TypedDict):
    """Classic facial-proportion analysis: forehead / mid-face / lower-face
    as a fraction of total face height (should sum to ~1.0)."""

    upper: float
    middle: float
    lower: float


class FacialMeasurements(TypedDict):
    """Structured, JSON-serializable geometric measurement set — the CV
    stage's sole output, and the prompt builder's sole numeric input.
    """

    face_width_to_height_ratio: float
    face_shape: str
    symmetry_score: float
    interocular_distance_ratio: float
    eye_width_ratio: float
    nose_width_ratio: float
    nose_length_ratio: float
    mouth_width_ratio: float
    lip_fullness_ratio: float
    jaw_width_ratio: float
    chin_width_ratio: float
    brow_to_eye_gap_ratio: float
    facial_thirds: FacialThirds


def _point(landmarks: FaceLandmarks, index: int) -> Landmark:
    return landmarks.points[index]


def _distance(a: Landmark, b: Landmark) -> float:
    """2D Euclidean distance (normalized image-relative coordinates)."""
    return math.hypot(a.x - b.x, a.y - b.y)


def _round(value: float, digits: int = 4) -> float:
    return round(value, digits)


def _symmetry_score(landmarks: FaceLandmarks, face_width: float) -> float:
    """1.0 = perfectly mirror-symmetric about the vertical midline, 0.0 = maximally asymmetric.

    Midline x is taken from the forehead/chin points, which sit on the
    face's vertical axis regardless of pose. For each mirrored pair, the
    deviation is how differently far each side sits from that midline,
    as a fraction of face width; the score is `1 - average deviation`,
    clamped to `[0, 1]`.
    """
    midline_x = (_point(landmarks, _FOREHEAD_TOP).x + _point(landmarks, _CHIN_BOTTOM).x) / 2

    deviations = []
    for index_a, index_b in _SYMMETRY_PAIRS:
        point_a = _point(landmarks, index_a)
        point_b = _point(landmarks, index_b)
        deviation = abs(abs(point_a.x - midline_x) - abs(point_b.x - midline_x))
        deviations.append(deviation / face_width)

    average_deviation = sum(deviations) / len(deviations)
    return max(0.0, min(1.0, 1.0 - average_deviation))


def _classify_face_shape(
    width_to_height_ratio: float, jaw_width_ratio: float, chin_width_ratio: float
) -> str:
    """Simplified, non-clinical heuristic — see module docstring assumption note.

    Thresholds are illustrative approximations of commonly-described face
    shapes, not a validated classifier.
    """
    if width_to_height_ratio >= 0.95:
        return "round" if chin_width_ratio >= 0.5 * jaw_width_ratio else "square"
    if width_to_height_ratio < 0.75:
        return "oblong"
    if chin_width_ratio < 0.55 * jaw_width_ratio:
        return "heart"
    if jaw_width_ratio >= 0.9:
        return "square"
    return "oval"


def compute_measurements(landmarks: FaceLandmarks) -> FacialMeasurements:
    """Derive the structured facial measurement set from detected landmarks.

    Args:
        landmarks: Output of `mediapipe_service.detect_landmarks`.

    Returns:
        A JSON-serializable `FacialMeasurements`, ready to persist as
        `facial_analyses.measurements` and to feed the prompt builder.
    """
    face_width = _distance(_point(landmarks, _FACE_EDGE_A), _point(landmarks, _FACE_EDGE_B))
    face_height = _distance(_point(landmarks, _FOREHEAD_TOP), _point(landmarks, _CHIN_BOTTOM))

    eye_width_a = _distance(_point(landmarks, _EYE_A_OUTER), _point(landmarks, _EYE_A_INNER))
    eye_width_b = _distance(_point(landmarks, _EYE_B_OUTER), _point(landmarks, _EYE_B_INNER))

    mouth_width = _distance(_point(landmarks, _MOUTH_CORNER_A), _point(landmarks, _MOUTH_CORNER_B))
    upper_lip_thickness = _distance(
        _point(landmarks, _UPPER_LIP_TOP), _point(landmarks, _UPPER_LIP_BOTTOM)
    )
    lower_lip_thickness = _distance(
        _point(landmarks, _LOWER_LIP_TOP), _point(landmarks, _LOWER_LIP_BOTTOM)
    )

    jaw_width = _distance(_point(landmarks, _JAW_A), _point(landmarks, _JAW_B))
    chin_width = _distance(_point(landmarks, _CHIN_WIDTH_A), _point(landmarks, _CHIN_WIDTH_B))

    brow_gap_a = _point(landmarks, _EYE_A_OUTER).y - _point(landmarks, _EYEBROW_A_TOP).y
    brow_gap_b = _point(landmarks, _EYE_B_OUTER).y - _point(landmarks, _EYEBROW_B_TOP).y

    brow_line_y = (_point(landmarks, _EYEBROW_A_TOP).y + _point(landmarks, _EYEBROW_B_TOP).y) / 2
    nose_base_y = (_point(landmarks, _NOSE_ALAR_A).y + _point(landmarks, _NOSE_ALAR_B).y) / 2
    forehead_y = _point(landmarks, _FOREHEAD_TOP).y
    chin_y = _point(landmarks, _CHIN_BOTTOM).y

    upper_third = brow_line_y - forehead_y
    middle_third = nose_base_y - brow_line_y
    lower_third = chin_y - nose_base_y
    thirds_total = upper_third + middle_third + lower_third

    jaw_width_ratio = jaw_width / face_width
    chin_width_ratio = chin_width / face_width
    width_to_height_ratio = face_width / face_height

    return {
        "face_width_to_height_ratio": _round(width_to_height_ratio),
        "face_shape": _classify_face_shape(
            width_to_height_ratio, jaw_width_ratio, chin_width_ratio
        ),
        "symmetry_score": _round(_symmetry_score(landmarks, face_width)),
        "interocular_distance_ratio": _round(
            _distance(_point(landmarks, _EYE_A_INNER), _point(landmarks, _EYE_B_INNER)) / face_width
        ),
        "eye_width_ratio": _round(((eye_width_a + eye_width_b) / 2) / face_width),
        "nose_width_ratio": _round(
            _distance(_point(landmarks, _NOSE_ALAR_A), _point(landmarks, _NOSE_ALAR_B)) / face_width
        ),
        "nose_length_ratio": _round(
            _distance(_point(landmarks, _NOSE_BRIDGE_TOP), _point(landmarks, _NOSE_TIP))
            / face_height
        ),
        "mouth_width_ratio": _round(mouth_width / face_width),
        "lip_fullness_ratio": _round((upper_lip_thickness + lower_lip_thickness) / mouth_width),
        "jaw_width_ratio": _round(jaw_width_ratio),
        "chin_width_ratio": _round(chin_width_ratio),
        "brow_to_eye_gap_ratio": _round(((brow_gap_a + brow_gap_b) / 2) / face_height),
        "facial_thirds": {
            "upper": _round(upper_third / thirds_total),
            "middle": _round(middle_third / thirds_total),
            "lower": _round(lower_third / thirds_total),
        },
    }

"""Profile-pose geometric measurement derivation (P2-CV-002).

`PHASE2_ARCHITECTURE.md` §7.1's feasibility classification names exactly
two non-frontal capabilities as "likely feasible for Phase 2": *2D angle
measurement within a single non-frontal pose (e.g. profile jaw angle)*
and *profile projection/protrusion (nasal/chin projection along the
profile silhouette), 2D silhouette-relative only, not 3D*. The three
measurements below are deliberately scoped to exactly those two
capabilities — nothing here claims 3D depth, population-normed values,
or cross-pose (left-vs-right) fusion, all of which §7.1 marks
🔴 requiring validation or ❌ not recommended.

Achievable *precision* for these measurements is explicitly unvalidated
(`P2-CV-CAL-001`, register `BLK-13`) — `reliability.py` caps every
non-frontal pose's reliability at `Medium` for exactly this reason. This
module only has to run and produce a value (P2-CV-002's acceptance
criteria); it does not claim the value is precise.
"""

import math
from typing import TypedDict

from app.modules.analysis.cv.mediapipe_service import FaceLandmarks, Landmark
from app.modules.analysis.cv.opencv_service import LANDMARK_INDICES


class ProfileMeasurements(TypedDict):
    nose_projection_ratio: float
    chin_projection_ratio: float
    jaw_angle_degrees: float


def _point(landmarks: FaceLandmarks, index: int) -> Landmark:
    return landmarks.points[index]


def compute_profile_measurements(landmarks: FaceLandmarks) -> ProfileMeasurements:
    """Derive silhouette-relative profile measurements from detected landmarks.

    Args:
        landmarks: Output of `mediapipe_service.detect_landmarks` run
            against a `LEFT_PROFILE`/`RIGHT_PROFILE` pose image.

    Returns:
        A JSON-serializable `ProfileMeasurements`.

    Raises:
        ZeroDivisionError: The forehead/chin landmarks collapsed to the
            same point (degenerate detection) — treated by the caller
            (`cv/phase2_extraction.py`) as a per-pose extraction failure,
            same as any other `CVError`.
    """
    forehead = _point(landmarks, LANDMARK_INDICES["forehead_top"])
    chin = _point(landmarks, LANDMARK_INDICES["chin_bottom"])
    nose_tip = _point(landmarks, LANDMARK_INDICES["nose_tip"])
    # "jaw_a" per opencv_service's own note: MediaPipe indices are used
    # without asserting anatomical laterality — in a profile shot only
    # one jaw point is meaningfully on the visible side regardless of
    # which named index is used.
    jaw = _point(landmarks, LANDMARK_INDICES["jaw_a"])
    chin_width_point = _point(landmarks, LANDMARK_INDICES["chin_width_a"])

    face_height = math.hypot(forehead.x - chin.x, forehead.y - chin.y)
    if face_height <= 1e-6:
        raise ZeroDivisionError("Degenerate profile landmarks: forehead/chin coincide.")

    # Reference line: the forehead-to-chin axis, the same axis
    # `capture/pose_validation.py::_check_pose_specific_regions` already
    # uses as a yaw-offset proxy for these poses — reused here as the
    # profile "midline" silhouette-relative measurements project against.
    midline_x = (forehead.x + chin.x) / 2.0

    nose_projection_ratio = abs(nose_tip.x - midline_x) / face_height
    chin_projection_ratio = abs(chin_width_point.x - midline_x) / face_height
    jaw_angle_degrees = math.degrees(math.atan2(chin.y - jaw.y, chin.x - jaw.x))

    return {
        "nose_projection_ratio": round(nose_projection_ratio, 4),
        "chin_projection_ratio": round(chin_projection_ratio, 4),
        "jaw_angle_degrees": round(jaw_angle_degrees, 2),
    }

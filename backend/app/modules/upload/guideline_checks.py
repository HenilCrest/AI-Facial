"""Photo-guideline checks run at upload time (PRD.md FR-006 / FR-007).

The on-screen checklist is not decoration — each item is evaluated against
the uploaded image before `validation_status` becomes `valid`. Checks use:

* MediaPipe Face Mesh (`analysis.cv.mediapipe_service.detect_landmarks`) for
  face presence, frontal pose, framing, distance, and expression proxies
* Pillow pixel heuristics for lighting evenness

These are deterministic heuristics sized for MVP usability, not clinical
guarantees (sunglasses/makeup remain best-effort). Failures produce a
human `rejection_reason` plus a per-item result list for the UI.
Background clutter is intentionally not enforced (client request).
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass

import numpy as np
from PIL import Image

from app.modules.analysis.cv.mediapipe_service import (
    CVError,
    FaceLandmarks,
    Landmark,
    ModelNotAvailableError,
    MultipleFacesDetectedError,
    NoFaceDetectedError,
    detect_landmarks,
)
from app.modules.analysis.cv.opencv_service import LANDMARK_INDICES

logger = logging.getLogger(__name__)

# Keep IDs aligned with `frontend/.../ValidationChecklist.tsx` GUIDANCE_ITEMS.
GUIDELINE_IDS: tuple[str, ...] = (
    "facing",
    "lighting",
    "framing",
    "clear",
    "expression",
    "distance",
)

# Face should occupy a substantial but not extreme share of the frame.
#
# Recalibrated (client-directed): the original 0.32/0.22 minimums were
# tuned for a close, phone-selfie-in-hand framing (the test suite's own
# "good portrait" fixture uses a 0.64 face-height fraction). A normal
# laptop-webcam photo taken at comfortable desk distance — the realistic
# case for this product — legitimately measures a much smaller face-height
# fraction (commonly ~0.18-0.30) even with the full face clearly visible,
# so the old thresholds rejected perfectly good desk-distance photos.
_MIN_FACE_HEIGHT_FRAC = 0.16
_MAX_FACE_HEIGHT_FRAC = 0.88
_MIN_FACE_WIDTH_FRAC = 0.12
_MAX_FACE_WIDTH_FRAC = 0.92
# "Arm's length" — too close (extreme selfie) vs too far. Kept just below
# `_MIN_FACE_HEIGHT_FRAC` (same relationship as before recalibration) so
# the two checks don't disagree in a narrow overlap band.
_TOO_CLOSE_FACE_HEIGHT = 0.82
_TOO_FAR_FACE_HEIGHT = 0.15
# Rough frontal pose: nose should sit near the horizontal mid-face.
_MAX_YAW_OFFSET = 0.12
_MAX_PITCH_OFFSET = 0.16
# Mouth openness relative to mouth width (smile / open mouth).
_MAX_MOUTH_OPEN_RATIO = 0.55
# Lighting: mean luminance and left/right balance on the face crop.
_MIN_MEAN_LUMA = 45.0
_MAX_MEAN_LUMA = 210.0
# Softened (client-directed): 1.55 rejected normal portraits with mild
# window/side light. 2.0 still catches strong half-face shadows, but
# allows typical desk/window lighting asymmetry.
_MAX_SIDE_LUMA_RATIO = 2.0


@dataclass(frozen=True)
class GuidelineCheck:
    """One checklist item outcome returned to the client."""

    id: str
    passed: bool
    message: str | None = None


@dataclass(frozen=True)
class GuidelineEvaluation:
    checks: tuple[GuidelineCheck, ...]
    rejection_reason: str | None


def _point(landmarks: FaceLandmarks, key: str) -> Landmark:
    return landmarks.points[LANDMARK_INDICES[key]]


def _all_failed(message: str) -> GuidelineEvaluation:
    checks = tuple(
        GuidelineCheck(id=item_id, passed=False, message=message) for item_id in GUIDELINE_IDS
    )
    return GuidelineEvaluation(checks=checks, rejection_reason=message)


def _check_lighting(rgb: np.ndarray, landmarks: FaceLandmarks) -> GuidelineCheck:
    h, w, _ = rgb.shape
    xs = [landmarks.points[i].x * w for i in range(len(landmarks.points))]
    ys = [landmarks.points[i].y * h for i in range(len(landmarks.points))]
    x0 = max(0, int(min(xs)) - 4)
    x1 = min(w, int(max(xs)) + 4)
    y0 = max(0, int(min(ys)) - 4)
    y1 = min(h, int(max(ys)) + 4)
    if x1 <= x0 or y1 <= y0:
        return GuidelineCheck("lighting", False, "Could not measure lighting on the face.")

    crop = rgb[y0:y1, x0:x1]
    luma = 0.299 * crop[:, :, 0] + 0.587 * crop[:, :, 1] + 0.114 * crop[:, :, 2]
    mean = float(np.mean(luma))
    if mean < _MIN_MEAN_LUMA:
        return GuidelineCheck(
            "lighting", False, "The face looks too dark — use brighter, even light."
        )
    if mean > _MAX_MEAN_LUMA:
        return GuidelineCheck("lighting", False, "The face looks overexposed — soften the light.")

    mid = crop.shape[1] // 2
    if mid < 1:
        return GuidelineCheck("lighting", True, None)
    left = float(np.mean(luma[:, :mid]))
    right = float(np.mean(luma[:, mid:]))
    ratio = max(left, right) / max(min(left, right), 1.0)
    if ratio > _MAX_SIDE_LUMA_RATIO:
        return GuidelineCheck(
            "lighting",
            False,
            "Lighting is uneven across the face — avoid strong side shadows.",
        )
    return GuidelineCheck("lighting", True, None)


def _check_geometry(landmarks: FaceLandmarks) -> dict[str, GuidelineCheck]:
    forehead = _point(landmarks, "forehead_top")
    chin = _point(landmarks, "chin_bottom")
    left = _point(landmarks, "face_edge_a")
    right = _point(landmarks, "face_edge_b")
    nose = _point(landmarks, "nose_tip")
    mouth_a = _point(landmarks, "mouth_corner_a")
    mouth_b = _point(landmarks, "mouth_corner_b")
    upper = _point(landmarks, "upper_lip_top")
    lower = _point(landmarks, "lower_lip_bottom")
    eye_a_outer = _point(landmarks, "eye_a_outer")
    eye_a_inner = _point(landmarks, "eye_a_inner")
    eye_b_outer = _point(landmarks, "eye_b_outer")
    eye_b_inner = _point(landmarks, "eye_b_inner")

    face_height = abs(chin.y - forehead.y)
    face_width = abs(right.x - left.x)
    mid_x = (left.x + right.x) / 2.0
    mid_y = (forehead.y + chin.y) / 2.0
    yaw_offset = abs(nose.x - mid_x) / max(face_width, 1e-6)
    pitch_offset = abs(nose.y - mid_y) / max(face_height, 1e-6)

    facing_ok = yaw_offset <= _MAX_YAW_OFFSET and pitch_offset <= _MAX_PITCH_OFFSET
    facing = GuidelineCheck(
        "facing",
        facing_ok,
        None if facing_ok else "Face the camera straight on — head looks tilted or turned.",
    )

    framing_ok = (
        _MIN_FACE_HEIGHT_FRAC <= face_height <= _MAX_FACE_HEIGHT_FRAC
        and _MIN_FACE_WIDTH_FRAC <= face_width <= _MAX_FACE_WIDTH_FRAC
        and forehead.y > 0.02
        and chin.y < 0.98
        and left.x > 0.02
        and right.x < 0.98
    )
    framing = GuidelineCheck(
        "framing",
        framing_ok,
        None if framing_ok else "Keep your full face in frame — chin to hairline, not cropped.",
    )

    if face_height > _TOO_CLOSE_FACE_HEIGHT:
        distance = GuidelineCheck(
            "distance",
            False,
            "You're too close to the camera — step back to about arm's length.",
        )
    elif face_height < _TOO_FAR_FACE_HEIGHT:
        distance = GuidelineCheck(
            "distance",
            False,
            "You're too far from the camera — move closer so your face fills more of the frame.",
        )
    else:
        distance = GuidelineCheck("distance", True, None)

    mouth_width = abs(mouth_b.x - mouth_a.x)
    mouth_open = abs(lower.y - upper.y) / max(mouth_width, 1e-6)
    expression_ok = mouth_open <= _MAX_MOUTH_OPEN_RATIO
    expression = GuidelineCheck(
        "expression",
        expression_ok,
        None if expression_ok else "Keep a neutral expression — mouth closed, no wide smile.",
    )

    # Occlusion proxy: both eyes should span a plausible width (sunglasses /
    # hair often collapse or distort the eye landmarks the mesh reports).
    eye_a = abs(eye_a_inner.x - eye_a_outer.x)
    eye_b = abs(eye_b_inner.x - eye_b_outer.x)
    clear_ok = eye_a > 0.015 and eye_b > 0.015 and abs(eye_a - eye_b) < 0.08
    clear = GuidelineCheck(
        "clear",
        clear_ok,
        None
        if clear_ok
        else "Eyes look obscured — remove sunglasses, hats, or hair over the face.",
    )

    return {
        "facing": facing,
        "framing": framing,
        "distance": distance,
        "expression": expression,
        "clear": clear,
    }


def evaluate_photo_guidelines(image_bytes: bytes) -> GuidelineEvaluation:
    """Run every checklist item against `image_bytes` (EXIF-stripped preferred)."""
    try:
        rgb = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
    except OSError:
        return _all_failed("The uploaded file could not be read as an image.")

    try:
        landmarks = detect_landmarks(image_bytes)
    except NoFaceDetectedError:
        message = "No face detected in the uploaded image."
        checks = []
        for item_id in GUIDELINE_IDS:
            if item_id == "lighting":
                checks.append(
                    GuidelineCheck(
                        "lighting", False, "Could not check lighting without a clear face."
                    )
                )
            else:
                checks.append(GuidelineCheck(item_id, False, message))
        return GuidelineEvaluation(tuple(checks), message)
    except MultipleFacesDetectedError:
        message = "More than one face was detected — use a photo of only you."
        checks = []
        for item_id in GUIDELINE_IDS:
            if item_id in {"facing", "clear", "framing", "distance", "expression"}:
                checks.append(GuidelineCheck(item_id, False, message))
            else:
                checks.append(
                    GuidelineCheck(
                        "lighting", False, "Could not check lighting with multiple faces."
                    )
                )
        return GuidelineEvaluation(tuple(checks), message)
    except ModelNotAvailableError:
        logger.error("Upload guideline check: FaceLandmarker model missing.", exc_info=True)
        message = "Face validation is temporarily unavailable. Please try again later."
        return _all_failed(message)
    except CVError as exc:
        logger.warning("Upload guideline check failed: %s", exc)
        message = "The photo could not be validated. Please try another."
        return _all_failed(message)

    geometry = _check_geometry(landmarks)
    lighting = _check_lighting(rgb, landmarks)

    by_id = {
        "facing": geometry["facing"],
        "lighting": lighting,
        "framing": geometry["framing"],
        "clear": geometry["clear"],
        "expression": geometry["expression"],
        "distance": geometry["distance"],
    }
    ordered_checks = tuple(by_id[item_id] for item_id in GUIDELINE_IDS)
    failed = [check for check in ordered_checks if not check.passed]
    if not failed:
        return GuidelineEvaluation(checks=ordered_checks, rejection_reason=None)

    # Prefer the first failed item's message as the summary the UI already shows.
    summary = failed[0].message or "This photo does not meet the photo guidelines."
    if len(failed) > 1:
        summary = f"{summary} ({len(failed)} guidelines need attention.)"
    return GuidelineEvaluation(checks=ordered_checks, rejection_reason=summary)

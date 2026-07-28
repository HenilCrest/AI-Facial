"""Deterministic CV pipeline orchestration (TASK-8.4): image -> measurements.

Composes landmark detection (`mediapipe_service.py`, TASK-8.2) and
measurement derivation (`opencv_service.py`, TASK-8.3) into the single
entry point the analysis service (TASK-8.9) calls for the CV stage.
`ARCHITECTURE.md` §10: CV failures are surfaced immediately with no
retry-with-backoff, since this stage is fast and deterministic — unlike
the LLM stage (`ai/retry.py`), there is no retry wrapper here.
"""

from app.modules.analysis.cv.mediapipe_service import (
    CVError,
    ImageUnreadableError,
    ModelNotAvailableError,
    MultipleFacesDetectedError,
    NoFaceDetectedError,
    detect_landmarks,
)
from app.modules.analysis.cv.opencv_service import FacialMeasurements, compute_measurements

__all__ = [
    "CVError",
    "ImageUnreadableError",
    "ModelNotAvailableError",
    "MultipleFacesDetectedError",
    "NoFaceDetectedError",
    "run_cv_pipeline",
]


def run_cv_pipeline(image_bytes: bytes) -> FacialMeasurements:
    """Run the full deterministic CV stage: detect landmarks, then measure.

    Args:
        image_bytes: Raw bytes of a previously-validated uploaded image.

    Returns:
        The structured `FacialMeasurements` for the single detected face.

    Raises:
        CVError: A CV-stage failure (typically one of `ImageUnreadableError`,
            `NoFaceDetectedError`, or `MultipleFacesDetectedError`). Callers
            map any `CVError` directly to a `failed` analysis — no retry,
            per `ARCHITECTURE.md` §10.
    """
    landmarks = detect_landmarks(image_bytes)
    return compute_measurements(landmarks)

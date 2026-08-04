"""Unit tests for photo-guideline evaluation at upload time."""

from unittest.mock import patch

from app.modules.analysis.cv.mediapipe_service import (
    FaceLandmarks,
    Landmark,
    NoFaceDetectedError,
)
from app.modules.upload.guideline_checks import evaluate_photo_guidelines
from tests.modules.upload.conftest import make_image_bytes


def _landmarks_for_good_portrait() -> FaceLandmarks:
    """Synthetic frontal landmarks that pass framing/distance/expression checks."""

    def lm(x: float, y: float, z: float = 0.0) -> Landmark:
        return Landmark(x=x, y=y, z=z)

    points = [lm(0.5, 0.5) for _ in range(478)]
    # Indices from opencv_service.LANDMARK_INDICES
    points[10] = lm(0.50, 0.18)  # forehead
    points[152] = lm(0.50, 0.82)  # chin
    points[234] = lm(0.28, 0.50)  # face edge a
    points[454] = lm(0.72, 0.50)  # face edge b
    points[1] = lm(0.50, 0.52)  # nose tip
    points[61] = lm(0.42, 0.68)  # mouth corner a
    points[291] = lm(0.58, 0.68)  # mouth corner b
    points[0] = lm(0.50, 0.66)  # upper lip top
    points[17] = lm(0.50, 0.70)  # lower lip bottom
    points[33] = lm(0.36, 0.42)  # eye a outer
    points[133] = lm(0.44, 0.42)  # eye a inner
    points[263] = lm(0.64, 0.42)  # eye b outer
    points[362] = lm(0.56, 0.42)  # eye b inner
    return FaceLandmarks(points=tuple(points))


class TestEvaluatePhotoGuidelines:
    def test_no_face_rejects_face_dependent_items(self) -> None:
        data = make_image_bytes(400, 400, "JPEG")

        with patch(
            "app.modules.upload.guideline_checks.detect_landmarks",
            side_effect=NoFaceDetectedError("No face was detected in the image."),
        ):
            result = evaluate_photo_guidelines(data)

        assert result.rejection_reason is not None
        assert "No face detected" in result.rejection_reason
        by_id = {check.id: check for check in result.checks}
        assert by_id["facing"].passed is False
        assert by_id["framing"].passed is False

    def test_good_landmarks_can_pass(self) -> None:
        # Soft flat grey image — low border variance, mid luminance.
        data = make_image_bytes(400, 400, "JPEG", color=(160, 160, 160))

        with patch(
            "app.modules.upload.guideline_checks.detect_landmarks",
            return_value=_landmarks_for_good_portrait(),
        ):
            result = evaluate_photo_guidelines(data)

        assert result.rejection_reason is None
        assert all(check.passed for check in result.checks)

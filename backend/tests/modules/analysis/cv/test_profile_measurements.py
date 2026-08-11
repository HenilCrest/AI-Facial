"""Tests for profile-pose geometric measurement derivation (P2-CV-002)."""

import pytest

from app.modules.analysis.cv.mediapipe_service import detect_landmarks
from app.modules.analysis.cv.profile_measurements import compute_profile_measurements
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes


class TestComputeProfileMeasurements:
    def test_returns_the_three_scoped_measurements(self) -> None:
        landmarks = detect_landmarks(make_synthetic_face_bytes())

        result = compute_profile_measurements(landmarks)

        assert set(result) == {
            "nose_projection_ratio",
            "chin_projection_ratio",
            "jaw_angle_degrees",
        }
        assert all(isinstance(v, float) for v in result.values())

    def test_is_deterministic_across_repeated_runs(self) -> None:
        image_bytes = make_synthetic_face_bytes()
        landmarks_a = detect_landmarks(image_bytes)
        landmarks_b = detect_landmarks(image_bytes)

        measurements_a = compute_profile_measurements(landmarks_a)
        measurements_b = compute_profile_measurements(landmarks_b)
        assert measurements_a == measurements_b

    def test_degenerate_forehead_chin_geometry_raises_zero_division_error(self) -> None:
        landmarks = detect_landmarks(make_synthetic_face_bytes())
        # Collapse forehead onto chin to force the degenerate-geometry path
        # `cv/phase2_extraction.py` catches as a `PoseExtractionError`.
        from app.modules.analysis.cv.opencv_service import LANDMARK_INDICES

        points = list(landmarks.points)
        points[LANDMARK_INDICES["forehead_top"]] = points[LANDMARK_INDICES["chin_bottom"]]
        collapsed = landmarks.__class__(points=points)

        with pytest.raises(ZeroDivisionError):
            compute_profile_measurements(collapsed)

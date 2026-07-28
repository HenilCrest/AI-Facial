"""Unit tests for MediaPipe landmark detection (TASK-8.2)."""

import pytest

from app.modules.analysis.cv.mediapipe_service import (
    ImageUnreadableError,
    MultipleFacesDetectedError,
    NoFaceDetectedError,
    detect_landmarks,
)
from tests.modules.analysis.cv.conftest import (
    make_blank_image_bytes,
    make_corrupted_image_bytes,
    make_multi_face_image_bytes,
    make_noise_image_bytes,
    make_synthetic_face_bytes,
)


class TestDetectLandmarks:
    def test_detects_a_clear_single_face(self) -> None:
        landmarks = detect_landmarks(make_synthetic_face_bytes())

        assert len(landmarks.points) == 478
        assert all(0.0 <= point.x <= 1.0 and 0.0 <= point.y <= 1.0 for point in landmarks.points)

    def test_is_deterministic_across_repeated_runs(self) -> None:
        """TASK-8.2 acceptance criteria: identical input -> identical output."""
        image_bytes = make_synthetic_face_bytes()

        first = detect_landmarks(image_bytes)
        second = detect_landmarks(image_bytes)

        assert first == second

    def test_blank_image_raises_no_face_detected(self) -> None:
        with pytest.raises(NoFaceDetectedError):
            detect_landmarks(make_blank_image_bytes())

    def test_noise_image_raises_no_face_detected(self) -> None:
        with pytest.raises(NoFaceDetectedError):
            detect_landmarks(make_noise_image_bytes())

    def test_multiple_faces_raises_distinct_error(self) -> None:
        with pytest.raises(MultipleFacesDetectedError):
            detect_landmarks(make_multi_face_image_bytes())

    def test_corrupted_bytes_raise_image_unreadable(self) -> None:
        with pytest.raises(ImageUnreadableError):
            detect_landmarks(make_corrupted_image_bytes())

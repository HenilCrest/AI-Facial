"""Unit tests for geometric measurement derivation (TASK-8.3).

Per `TESTING_PLAN.md`'s deterministic-CV discipline, measurement math is
tested with hand-built landmark fixtures at known coordinates so expected
ratios can be asserted exactly — not against real detection output, which
belongs to `test_mediapipe_service.py`.
"""

from app.modules.analysis.cv.mediapipe_service import FaceLandmarks, Landmark, detect_landmarks
from app.modules.analysis.cv.opencv_service import compute_measurements
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

_NUM_LANDMARKS = 478


def _symmetric_face_landmarks() -> FaceLandmarks:
    """478 points at (0.5, 0.5) by default, with just the indices this
    module reads overridden to describe a perfectly symmetric, known-ratio
    synthetic face centered on x=0.5.
    """
    points = [Landmark(x=0.5, y=0.5, z=0.0) for _ in range(_NUM_LANDMARKS)]

    def set_point(index: int, x: float, y: float) -> None:
        points[index] = Landmark(x=x, y=y, z=0.0)

    # Face bounding box: width 0.6 (x: 0.2-0.8), height 0.6 (y: 0.1-0.7).
    set_point(10, 0.5, 0.1)  # forehead top
    set_point(152, 0.5, 0.7)  # chin bottom
    set_point(234, 0.2, 0.4)  # face edge A
    set_point(454, 0.8, 0.4)  # face edge B

    # Jaw: width 0.5 (x: 0.25-0.75).
    set_point(136, 0.25, 0.6)
    set_point(365, 0.75, 0.6)
    # Chin width: 0.2 (x: 0.4-0.6).
    set_point(149, 0.4, 0.65)
    set_point(378, 0.6, 0.65)

    # Eyes: each 0.05 wide, inner corners 0.1 apart (x: 0.45/0.55), outer at 0.4/0.6.
    set_point(33, 0.4, 0.3)  # eye A outer
    set_point(133, 0.45, 0.3)  # eye A inner
    set_point(362, 0.55, 0.3)  # eye B inner
    set_point(263, 0.6, 0.3)  # eye B outer

    # Eyebrows directly above eyes' outer corners (y offset 0.05).
    set_point(105, 0.4, 0.25)
    set_point(334, 0.6, 0.25)

    # Nose: bridge at y=0.3 (eye line), tip at y=0.45, alar base 0.1 wide at y=0.45.
    set_point(168, 0.5, 0.3)
    set_point(1, 0.5, 0.45)
    set_point(48, 0.45, 0.45)
    set_point(278, 0.55, 0.45)

    # Mouth: corners 0.3 apart (x: 0.35-0.65) at y=0.55; lips each 0.02 thick.
    set_point(61, 0.35, 0.55)
    set_point(291, 0.65, 0.55)
    set_point(0, 0.5, 0.53)
    set_point(13, 0.5, 0.55)
    set_point(14, 0.5, 0.56)
    set_point(17, 0.5, 0.58)

    return FaceLandmarks(points=tuple(points))


class TestComputeMeasurements:
    def test_returns_all_expected_fields(self) -> None:
        measurements = compute_measurements(_symmetric_face_landmarks())

        expected_keys = {
            "face_width_to_height_ratio",
            "face_shape",
            "symmetry_score",
            "interocular_distance_ratio",
            "eye_width_ratio",
            "nose_width_ratio",
            "nose_length_ratio",
            "mouth_width_ratio",
            "lip_fullness_ratio",
            "jaw_width_ratio",
            "chin_width_ratio",
            "brow_to_eye_gap_ratio",
            "facial_thirds",
        }
        assert expected_keys.issubset(measurements.keys())

    def test_face_width_to_height_ratio_matches_known_geometry(self) -> None:
        """Face width 0.6, height 0.6 -> ratio exactly 1.0."""
        measurements = compute_measurements(_symmetric_face_landmarks())

        assert measurements["face_width_to_height_ratio"] == 1.0

    def test_interocular_distance_ratio_matches_known_geometry(self) -> None:
        """Inner-corner distance 0.1 / face width 0.6."""
        measurements = compute_measurements(_symmetric_face_landmarks())

        assert measurements["interocular_distance_ratio"] == round(0.1 / 0.6, 4)

    def test_mouth_width_ratio_matches_known_geometry(self) -> None:
        """Mouth width 0.3 / face width 0.6 = 0.5."""
        measurements = compute_measurements(_symmetric_face_landmarks())

        assert measurements["mouth_width_ratio"] == 0.5

    def test_jaw_width_ratio_matches_known_geometry(self) -> None:
        """Jaw width 0.5 / face width 0.6."""
        measurements = compute_measurements(_symmetric_face_landmarks())

        assert measurements["jaw_width_ratio"] == round(0.5 / 0.6, 4)

    def test_perfectly_mirrored_landmarks_score_maximum_symmetry(self) -> None:
        measurements = compute_measurements(_symmetric_face_landmarks())

        assert measurements["symmetry_score"] == 1.0

    def test_asymmetric_landmarks_score_lower_symmetry(self) -> None:
        landmarks = _symmetric_face_landmarks()
        points = list(landmarks.points)
        # Shift one eye's outer corner further from the midline than its pair.
        points[33] = Landmark(x=0.3, y=0.3, z=0.0)
        asymmetric = FaceLandmarks(points=tuple(points))

        measurements = compute_measurements(asymmetric)

        assert measurements["symmetry_score"] < 1.0

    def test_facial_thirds_sum_to_one(self) -> None:
        measurements = compute_measurements(_symmetric_face_landmarks())

        thirds = measurements["facial_thirds"]
        assert round(thirds["upper"] + thirds["middle"] + thirds["lower"], 4) == 1.0

    def test_is_deterministic_given_identical_landmarks(self) -> None:
        landmarks = _symmetric_face_landmarks()

        assert compute_measurements(landmarks) == compute_measurements(landmarks)

    def test_result_is_json_serializable(self) -> None:
        import json

        measurements = compute_measurements(_symmetric_face_landmarks())

        json.dumps(measurements)  # must not raise


class TestIntegrationWithRealDetection:
    """Sanity check against actual MediaPipe output, not just hand-built fixtures."""

    def test_computes_measurements_from_a_detected_face(self) -> None:
        landmarks = detect_landmarks(make_synthetic_face_bytes())

        measurements = compute_measurements(landmarks)

        assert 0.0 <= measurements["symmetry_score"] <= 1.0
        assert measurements["face_width_to_height_ratio"] > 0
        assert measurements["face_shape"] in {"oval", "round", "square", "heart", "oblong"}

"""Tests for skin left/right tone & texture symmetry (P2-SCORE-SKIN-001,
explicit product direction, 2026-08-10 session).
"""

import pytest

from app.modules.analysis.cv.mediapipe_service import detect_landmarks
from app.modules.analysis.cv.opencv_service import LANDMARK_INDICES
from app.modules.analysis.cv.skin_measurements import SkinMeasurementError, compute_skin_symmetry
from tests.modules.analysis.cv.conftest import make_blank_image_bytes, make_synthetic_face_bytes


class TestComputeSkinSymmetry:
    def test_returns_a_bounded_float(self) -> None:
        face = make_synthetic_face_bytes()
        landmarks = detect_landmarks(face)

        score = compute_skin_symmetry(face, landmarks)

        assert isinstance(score, float)
        assert 0.0 <= score <= 1.0

    def test_symmetric_synthetic_face_scores_highly(self) -> None:
        """The fixture's cheeks are drawn as flat, identical color on both
        sides — a near-perfect left/right match is the expected outcome,
        not a coincidence."""
        face = make_synthetic_face_bytes()
        landmarks = detect_landmarks(face)

        score = compute_skin_symmetry(face, landmarks)

        assert score > 0.9

    def test_is_deterministic_across_repeated_runs(self) -> None:
        face = make_synthetic_face_bytes()
        landmarks = detect_landmarks(face)

        score_a = compute_skin_symmetry(face, landmarks)
        score_b = compute_skin_symmetry(face, landmarks)

        assert score_a == score_b

    def test_undecodable_image_bytes_raises(self) -> None:
        face = make_synthetic_face_bytes()
        landmarks = detect_landmarks(face)

        with pytest.raises(SkinMeasurementError):
            compute_skin_symmetry(b"not an image", landmarks)

    def test_degenerate_cheek_region_raises(self) -> None:
        """Collapsing a region's landmarks onto each other (e.g. detection
        noise on an atypical face) must fail loudly, not silently sample a
        near-empty/meaningless pixel region."""
        face = make_synthetic_face_bytes()
        landmarks = detect_landmarks(face)
        points = list(landmarks.points)
        points[LANDMARK_INDICES["face_edge_a"]] = points[LANDMARK_INDICES["nose_alar_a"]]
        collapsed = landmarks.__class__(points=points)

        with pytest.raises(SkinMeasurementError):
            compute_skin_symmetry(face, collapsed)

    def test_blank_image_with_mismatched_landmarks_raises_not_crashes(self) -> None:
        """Landmarks detected against one image, reused against a
        differently-sized/blank image — an edge case that must degrade to
        `SkinMeasurementError`, never an unhandled exception, mirroring
        every other per-pose extraction failure in this codebase."""
        face_landmarks = detect_landmarks(make_synthetic_face_bytes())
        blank = make_blank_image_bytes(size=10)

        with pytest.raises(SkinMeasurementError):
            compute_skin_symmetry(blank, face_landmarks)

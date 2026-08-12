"""Tests for per-pose deterministic CV extraction (P2-CV-002).

Per the task's Testing Notes: "unit test per pose type against sample
images." Uses the same procedurally-drawn synthetic face fixture as
Phase 1's `test_pipeline.py`, run through `extract_pose_signals` once per
pose type — this module doesn't validate pose framing itself (Phase 4's
capture-time validation owns that), so the same image is a valid input
for every pose type here.
"""

import pytest

from app.db.models.pose_image import POSE_TYPES
from app.modules.analysis.cv.mediapipe_service import CVError, NoFaceDetectedError
from app.modules.analysis.cv.phase2_extraction import extract_pose_signals
from tests.modules.analysis.cv.conftest import make_blank_image_bytes, make_synthetic_face_bytes

_FRONTAL_LIKE_POSES = ("FRONT_FACE", "SMILE", "LEFT_45", "RIGHT_45")
_PROFILE_POSES = ("LEFT_PROFILE", "RIGHT_PROFILE")


class TestExtractPoseSignals:
    def test_unknown_pose_type_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="Unknown pose_type"):
            extract_pose_signals("NOT_A_POSE", make_synthetic_face_bytes())

    def test_top_of_head_returns_no_values_without_raising(self) -> None:
        result = extract_pose_signals("TOP_OF_HEAD", make_synthetic_face_bytes())
        assert result == {"pose_type": "TOP_OF_HEAD", "values": {}}

    @pytest.mark.parametrize("pose_type", _FRONTAL_LIKE_POSES)
    def test_frontal_like_poses_produce_the_flattened_frontal_signal_set(
        self, pose_type: str
    ) -> None:
        result = extract_pose_signals(pose_type, make_synthetic_face_bytes())

        assert result["pose_type"] == pose_type
        expected = {
            "brow_to_eye_gap_ratio",
            "interocular_distance_ratio",
            "eye_width_ratio",
            "nose_width_ratio",
            "nose_length_ratio",
            "mouth_width_ratio",
            "lip_fullness_ratio",
            "jaw_width_ratio",
            "chin_width_ratio",
            "face_width_to_height_ratio",
            "symmetry_score",
        }
        # FRONT_FACE alone additionally carries `skin_symmetry_score`
        # (`cv/skin_measurements.py`) — a pixel-based tone/texture
        # comparison scoped to the one pose with the most consistent
        # lighting/angle, not the geometric ratios every frontal-like pose
        # shares.
        if pose_type == "FRONT_FACE":
            expected = expected | {"skin_symmetry_score"}
        assert set(result["values"]) == expected
        assert all(isinstance(v, float) for v in result["values"].values())

    @pytest.mark.parametrize("pose_type", _PROFILE_POSES)
    def test_profile_poses_produce_the_profile_signal_set(self, pose_type: str) -> None:
        result = extract_pose_signals(pose_type, make_synthetic_face_bytes())

        assert result["pose_type"] == pose_type
        assert set(result["values"]) == {
            "nose_projection_ratio",
            "chin_projection_ratio",
            "jaw_angle_degrees",
        }

    def test_all_seven_confirmed_pose_types_are_handled(self) -> None:
        for pose_type in POSE_TYPES:
            extract_pose_signals(pose_type, make_synthetic_face_bytes())

    def test_no_face_detected_raises_typed_cv_error(self) -> None:
        with pytest.raises((CVError, NoFaceDetectedError)):
            extract_pose_signals("FRONT_FACE", make_blank_image_bytes())

    def test_skin_symmetry_failure_does_not_fail_front_faces_other_measurements(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A skin-sampling failure is caught locally (module docstring) —
        FRONT_FACE's unrelated geometric measurements must still come
        back, just without `skin_symmetry_score`."""
        from app.modules.analysis.cv import phase2_extraction
        from app.modules.analysis.cv.skin_measurements import SkinMeasurementError

        def _always_fails(*_args: object, **_kwargs: object) -> float:
            raise SkinMeasurementError("forced failure for this test")

        monkeypatch.setattr(phase2_extraction, "compute_skin_symmetry", _always_fails)

        result = extract_pose_signals("FRONT_FACE", make_synthetic_face_bytes())

        assert "skin_symmetry_score" not in result["values"]
        assert "jaw_width_ratio" in result["values"]

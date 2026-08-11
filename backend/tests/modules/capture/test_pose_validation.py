"""Tests for Phase 4's pose/image-quality validation pipeline (P2-VAL-001–006)."""

import io
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image

from app.modules.analysis.cv.mediapipe_service import FaceLandmarks, Landmark
from app.modules.capture.pose_validation import (
    PoseValidationConfig,
    SiblingSignature,
    _check_duplicate,
    _check_framing,
    _check_identity,
    _check_lighting,
    _check_obstruction,
    _check_pose_specific_regions,
    _check_sharpness,
    _compute_average_hash,
    _default_pose_correctness_classifier,
    _face_identity_signature,
    _hamming_distance,
    build_pose_validation_config,
    run_pose_validation_pipeline,
)
from tests.modules.analysis.cv.conftest import (
    make_blank_image_bytes,
    make_corrupted_image_bytes,
    make_multi_face_image_bytes,
    make_synthetic_face_bytes,
)

_DEFAULT_CONFIG_KWARGS: dict[str, float] = dict(
    sharpness_min_variance=30.0,
    lighting_min_mean_luma=40.0,
    lighting_max_mean_luma=215.0,
    lighting_max_side_luma_ratio=2.2,
    min_face_height_frac=0.12,
    max_face_height_frac=0.92,
    min_face_width_frac=0.10,
    max_face_width_frac=0.95,
    min_eye_span_frac=0.015,
    frontal_max_yaw_offset=0.15,
    angle45_min_yaw_offset=0.08,
    angle45_max_yaw_offset=0.50,
    profile_min_yaw_offset=0.20,
    duplicate_hash_max_distance=8,
    identity_max_ratio_deviation=0.12,
)


def _config(**overrides: float) -> PoseValidationConfig:
    """A permissive baseline config — individual tests tighten one field at a time."""
    return PoseValidationConfig(**{**_DEFAULT_CONFIG_KWARGS, **overrides})


def _lm(x: float, y: float, z: float = 0.0) -> Landmark:
    return Landmark(x=x, y=y, z=z)


def _landmarks(
    *,
    nose_x: float = 0.5,
    face_edge_a_x: float = 0.30,
    face_edge_b_x: float = 0.70,
    forehead_y: float = 0.18,
    chin_y: float = 0.82,
    eye_a_span: float = 0.08,
    eye_b_span: float = 0.08,
    jaw_a_x: float = 0.35,
    jaw_b_x: float = 0.65,
    nose_alar_a_x: float = 0.47,
    nose_alar_b_x: float = 0.53,
    mouth_a_x: float = 0.42,
    mouth_b_x: float = 0.58,
) -> FaceLandmarks:
    """Minimal crafted landmarks — only the indices the checks under test read matter."""
    points = [_lm(0.5, 0.5) for _ in range(478)]
    points[10] = _lm(0.5, forehead_y)  # forehead_top
    points[152] = _lm(0.5, chin_y)  # chin_bottom
    points[234] = _lm(face_edge_a_x, 0.5)  # face_edge_a
    points[454] = _lm(face_edge_b_x, 0.5)  # face_edge_b
    points[1] = _lm(nose_x, 0.5)  # nose_tip
    points[33] = _lm(0.36, 0.42)  # eye_a_outer
    points[133] = _lm(0.36 + eye_a_span, 0.42)  # eye_a_inner
    points[263] = _lm(0.64, 0.42)  # eye_b_outer
    points[362] = _lm(0.64 - eye_b_span, 0.42)  # eye_b_inner
    points[136] = _lm(jaw_a_x, 0.7)  # jaw_a
    points[365] = _lm(jaw_b_x, 0.7)  # jaw_b
    points[48] = _lm(nose_alar_a_x, 0.55)  # nose_alar_a
    points[278] = _lm(nose_alar_b_x, 0.55)  # nose_alar_b
    points[61] = _lm(mouth_a_x, 0.75)  # mouth_corner_a
    points[291] = _lm(mouth_b_x, 0.75)  # mouth_corner_b
    return FaceLandmarks(points=tuple(points))


class TestBuildPoseValidationConfig:
    def test_maps_every_settings_field(self) -> None:
        from app.core.config import Settings

        settings = Settings(
            _env_file=None,  # type: ignore[call-arg]
            database_url="unused",
            session_secret="unused",
            pose_validation_sharpness_min_variance=99.0,
        )

        config = build_pose_validation_config(settings)

        assert config.sharpness_min_variance == 99.0
        assert config.lighting_min_mean_luma == settings.pose_validation_lighting_min_mean_luma
        assert config.profile_min_yaw_offset == settings.pose_validation_profile_min_yaw_offset


class TestDefaultPoseCorrectnessClassifier:
    def test_always_passes_with_no_detected_pose(self) -> None:
        """P2-VAL-003: scaffold-only — no classification decision is made (BLK-06)."""
        for pose_type in ("FRONT_FACE", "LEFT_PROFILE", "TOP_OF_HEAD"):
            result = _default_pose_correctness_classifier(pose_type, None)
            assert result == {"passed": True, "detected_pose": None}


class TestCheckFraming:
    def test_within_bounds_passes(self) -> None:
        result = _check_framing(0.5, 0.6, _config())
        assert result["passed"] is True

    def test_too_close_fails(self) -> None:
        result = _check_framing(0.5, 0.97, _config())
        assert result["passed"] is False

    def test_too_far_fails(self) -> None:
        result = _check_framing(0.05, 0.05, _config())
        assert result["passed"] is False

    def test_threshold_is_configurable(self) -> None:
        # A frame that fails the default bounds passes once the config is
        # widened — proves the tolerance isn't hardcoded (P2-VAL-004).
        result = _check_framing(0.5, 0.97, _config(max_face_height_frac=0.99))
        assert result["passed"] is True


class TestCheckObstruction:
    def test_normal_eye_span_passes(self) -> None:
        landmarks = _landmarks(eye_a_span=0.08, eye_b_span=0.08)
        result = _check_obstruction(landmarks, _config(), pose_type="FRONT_FACE")
        assert result["passed"] is True
        assert "detail" not in result

    def test_collapsed_eye_span_fails_with_detail(self) -> None:
        landmarks = _landmarks(eye_a_span=0.001, eye_b_span=0.08)
        result = _check_obstruction(landmarks, _config(), pose_type="FRONT_FACE")
        assert result["passed"] is False
        assert result["detail"]

    def test_profile_passes_when_only_near_eye_meets_span(self) -> None:
        """Far-eye foreshortening on a clear profile must not count as obstruction."""
        landmarks = _landmarks(eye_a_span=0.001, eye_b_span=0.08)
        result = _check_obstruction(landmarks, _config(), pose_type="RIGHT_PROFILE")
        assert result["passed"] is True

    def test_threshold_is_configurable(self) -> None:
        landmarks = _landmarks(eye_a_span=0.001, eye_b_span=0.001)
        result = _check_obstruction(
            landmarks, _config(min_eye_span_frac=0.0001), pose_type="FRONT_FACE"
        )
        assert result["passed"] is True


class TestCheckSharpness:
    def test_sharp_image_passes(self) -> None:
        # High-frequency checkerboard — large Laplacian variance.
        size = 40
        rgb = np.zeros((size, size, 3), dtype=np.uint8)
        rgb[::2, ::2] = 255
        rgb[1::2, 1::2] = 255
        landmarks = _landmarks(forehead_y=0.0, chin_y=1.0, face_edge_a_x=0.0, face_edge_b_x=1.0)

        result = _check_sharpness(rgb, landmarks, _config())

        assert result["passed"] is True

    def test_flat_image_fails(self) -> None:
        size = 40
        rgb = np.full((size, size, 3), 128, dtype=np.uint8)
        landmarks = _landmarks(forehead_y=0.0, chin_y=1.0, face_edge_a_x=0.0, face_edge_b_x=1.0)

        result = _check_sharpness(rgb, landmarks, _config())

        assert result["passed"] is False

    def test_threshold_is_configurable(self) -> None:
        size = 40
        rgb = np.full((size, size, 3), 128, dtype=np.uint8)
        landmarks = _landmarks(forehead_y=0.0, chin_y=1.0, face_edge_a_x=0.0, face_edge_b_x=1.0)

        result = _check_sharpness(rgb, landmarks, _config(sharpness_min_variance=-1.0))

        assert result["passed"] is True


class TestCheckLighting:
    def test_mid_luminance_passes(self) -> None:
        size = 40
        rgb = np.full((size, size, 3), 128, dtype=np.uint8)
        landmarks = _landmarks(forehead_y=0.0, chin_y=1.0, face_edge_a_x=0.0, face_edge_b_x=1.0)

        result = _check_lighting(rgb, landmarks, _config())

        assert result["passed"] is True

    def test_too_dark_fails(self) -> None:
        size = 40
        rgb = np.full((size, size, 3), 5, dtype=np.uint8)
        landmarks = _landmarks(forehead_y=0.0, chin_y=1.0, face_edge_a_x=0.0, face_edge_b_x=1.0)

        result = _check_lighting(rgb, landmarks, _config())

        assert result["passed"] is False

    def test_too_bright_fails(self) -> None:
        size = 40
        rgb = np.full((size, size, 3), 250, dtype=np.uint8)
        landmarks = _landmarks(forehead_y=0.0, chin_y=1.0, face_edge_a_x=0.0, face_edge_b_x=1.0)

        result = _check_lighting(rgb, landmarks, _config())

        assert result["passed"] is False

    def test_uneven_side_lighting_fails(self) -> None:
        size = 40
        rgb = np.full((size, size, 3), 128, dtype=np.uint8)
        rgb[:, : size // 2] = 10  # left half much darker than right half
        landmarks = _landmarks(forehead_y=0.0, chin_y=1.0, face_edge_a_x=0.0, face_edge_b_x=1.0)

        result = _check_lighting(rgb, landmarks, _config())

        assert result["passed"] is False

    def test_threshold_is_configurable(self) -> None:
        size = 40
        rgb = np.full((size, size, 3), 5, dtype=np.uint8)
        landmarks = _landmarks(forehead_y=0.0, chin_y=1.0, face_edge_a_x=0.0, face_edge_b_x=1.0)

        result = _check_lighting(rgb, landmarks, _config(lighting_min_mean_luma=0.0))

        assert result["passed"] is True


class TestCheckPoseSpecificRegions:
    def test_top_of_head_always_passes_with_placeholder_detail(self) -> None:
        landmarks = _landmarks()
        result = _check_pose_specific_regions("TOP_OF_HEAD", landmarks, 0.4, _config())
        assert result["passed"] is True
        assert "BLK-06" in result["detail"]

    @pytest.mark.parametrize("pose_type", ["FRONT_FACE", "SMILE"])
    def test_frontal_poses_pass_when_yaw_near_zero(self, pose_type: str) -> None:
        landmarks = _landmarks(nose_x=0.5)  # face spans [0.30, 0.70] -> yaw offset 0
        result = _check_pose_specific_regions(pose_type, landmarks, 0.4, _config())
        assert result["passed"] is True

    @pytest.mark.parametrize("pose_type", ["FRONT_FACE", "SMILE"])
    def test_frontal_poses_fail_when_turned(self, pose_type: str) -> None:
        landmarks = _landmarks(nose_x=0.62)  # yaw offset = 0.12/0.40 = 0.30
        result = _check_pose_specific_regions(pose_type, landmarks, 0.4, _config())
        assert result["passed"] is False
        assert result["detail"]

    @pytest.mark.parametrize("pose_type", ["LEFT_45", "RIGHT_45"])
    def test_45_degree_poses_pass_in_band(self, pose_type: str) -> None:
        landmarks = _landmarks(nose_x=0.56)  # yaw offset = 0.06/0.40 = 0.15, within [0.08, 0.50]
        result = _check_pose_specific_regions(pose_type, landmarks, 0.4, _config())
        assert result["passed"] is True

    @pytest.mark.parametrize("pose_type", ["LEFT_45", "RIGHT_45"])
    def test_45_degree_poses_fail_when_too_frontal(self, pose_type: str) -> None:
        landmarks = _landmarks(nose_x=0.505)  # yaw offset = 0.005/0.40 = 0.0125, below 0.08
        result = _check_pose_specific_regions(pose_type, landmarks, 0.4, _config())
        assert result["passed"] is False

    @pytest.mark.parametrize("pose_type", ["LEFT_PROFILE", "RIGHT_PROFILE"])
    def test_profile_poses_pass_when_fully_turned(self, pose_type: str) -> None:
        landmarks = _landmarks(nose_x=0.62)  # yaw offset = 0.12/0.40 = 0.30, above 0.20
        result = _check_pose_specific_regions(pose_type, landmarks, 0.4, _config())
        assert result["passed"] is True

    @pytest.mark.parametrize("pose_type", ["LEFT_PROFILE", "RIGHT_PROFILE"])
    def test_profile_poses_fail_when_too_frontal(self, pose_type: str) -> None:
        landmarks = _landmarks(nose_x=0.5)
        result = _check_pose_specific_regions(pose_type, landmarks, 0.4, _config())
        assert result["passed"] is False

    def test_unknown_pose_type_raises(self) -> None:
        with pytest.raises(ValueError):
            _check_pose_specific_regions("NOT_A_POSE", _landmarks(), 0.4, _config())


class TestRunPoseValidationPipeline:
    """End-to-end pipeline behavior (P2-VAL-002, P2-VAL-006) against real images/detection."""

    def test_good_frontal_photo_is_overall_usable(self) -> None:
        details = run_pose_validation_pipeline(
            "FRONT_FACE", make_synthetic_face_bytes(400), _config()
        )

        assert details["face_detected"] is True
        assert details["single_usable_face"] is True
        assert details["pose_correctness"]["passed"] is True
        assert details["sharpness"]["passed"] is True
        assert details["lighting"]["passed"] is True
        assert details["framing"]["passed"] is True
        assert details["overall_usable"] is True
        assert details["rejection_reasons"] == []

    def test_no_face_rejects_with_face_detected_false(self) -> None:
        details = run_pose_validation_pipeline(
            "FRONT_FACE", make_blank_image_bytes(300), _config()
        )

        assert details["face_detected"] is False
        assert details["single_usable_face"] is False
        assert details["overall_usable"] is False
        assert "face_detected" in details["rejection_reasons"]

    def test_multiple_faces_rejects_with_single_usable_face_false(self) -> None:
        details = run_pose_validation_pipeline(
            "FRONT_FACE", make_multi_face_image_bytes(), _config()
        )

        assert details["face_detected"] is True
        assert details["single_usable_face"] is False
        assert details["overall_usable"] is False
        assert "single_usable_face" in details["rejection_reasons"]

    def test_corrupted_file_rejects_gracefully(self) -> None:
        details = run_pose_validation_pipeline(
            "FRONT_FACE", make_corrupted_image_bytes(), _config()
        )

        assert details["face_detected"] is False
        assert details["overall_usable"] is False

    def test_a_single_failing_check_alone_makes_overall_usable_false(self) -> None:
        """P2-VAL-006: overall_usable is the AND of every sub-check."""
        with patch(
            "app.modules.capture.pose_validation.detect_landmarks",
            return_value=_landmarks(nose_x=0.5),
        ):
            # Everything else about this synthetic frame is fine except an
            # impossibly high sharpness bar — isolates exactly one failure.
            details = run_pose_validation_pipeline(
                "FRONT_FACE",
                make_synthetic_face_bytes(400),
                _config(sharpness_min_variance=10_000_000.0),
            )

        assert details["sharpness"]["passed"] is False
        assert details["overall_usable"] is False
        assert details["rejection_reasons"] == ["sharpness"]

    def test_custom_pose_correctness_classifier_can_reject(self) -> None:
        """P2-VAL-003's interface is pluggable — a real classifier can veto without changes."""

        def always_reject(pose_type: str, landmarks: FaceLandmarks | None) -> dict:
            return {"passed": False, "detected_pose": "FRONT_FACE"}

        details = run_pose_validation_pipeline(
            "LEFT_PROFILE",
            make_synthetic_face_bytes(400),
            _config(),
            pose_correctness_classifier=always_reject,
        )

        assert details["pose_correctness"] == {"passed": False, "detected_pose": "FRONT_FACE"}
        assert details["overall_usable"] is False
        assert "pose_correctness" in details["rejection_reasons"]

    def test_content_hash_and_identity_signature_are_populated_on_success(self) -> None:
        details = run_pose_validation_pipeline(
            "FRONT_FACE", make_synthetic_face_bytes(400), _config()
        )

        assert details["content_hash"]
        assert details["identity_signature"] is not None
        assert len(details["identity_signature"]) > 0

    def test_duplicate_sibling_photo_rejects(self) -> None:
        with patch(
            "app.modules.capture.pose_validation.detect_landmarks",
            return_value=_landmarks(nose_x=0.5),
        ):
            image_bytes = make_synthetic_face_bytes(400)
            same_hash = _compute_average_hash(
                np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
            )
            sibling = SiblingSignature(
                pose_type="SMILE", content_hash=same_hash, identity_signature=None
            )

            details = run_pose_validation_pipeline(
                "FRONT_FACE", image_bytes, _config(), sibling_signatures=(sibling,)
            )

        assert details["duplicate_photo"]["passed"] is False
        assert "SMILE" in details["duplicate_photo"]["detail"]
        assert details["overall_usable"] is False
        assert "duplicate_photo" in details["rejection_reasons"]

    def test_distinct_sibling_photo_does_not_trigger_duplicate(self) -> None:
        with patch(
            "app.modules.capture.pose_validation.detect_landmarks",
            return_value=_landmarks(nose_x=0.5),
        ):
            sibling = SiblingSignature(
                pose_type="SMILE", content_hash="0" * 64, identity_signature=None
            )
            details = run_pose_validation_pipeline(
                "FRONT_FACE",
                make_synthetic_face_bytes(400),
                _config(),
                sibling_signatures=(sibling,),
            )

        assert details["duplicate_photo"]["passed"] is True

    def test_inconsistent_sibling_identity_rejects(self) -> None:
        with patch(
            "app.modules.capture.pose_validation.detect_landmarks",
            return_value=_landmarks(nose_x=0.5),
        ):
            mismatched_sibling = SiblingSignature(
                pose_type="SMILE",
                content_hash="0" * 64,
                identity_signature=[0.9, 0.9, 0.9, 0.9, 0.9],
            )
            details = run_pose_validation_pipeline(
                "FRONT_FACE",
                make_synthetic_face_bytes(400),
                _config(),
                sibling_signatures=(mismatched_sibling,),
            )

        assert details["face_identity_consistent"]["passed"] is False
        assert "SMILE" in details["face_identity_consistent"]["detail"]
        assert details["overall_usable"] is False
        assert "face_identity_consistent" in details["rejection_reasons"]


class TestComputeAverageHash:
    def test_identical_images_hash_identically(self) -> None:
        rgb = np.zeros((40, 40, 3), dtype=np.uint8)
        rgb[::2, ::2] = 255
        assert _compute_average_hash(rgb) == _compute_average_hash(rgb.copy())

    def test_different_images_hash_differently(self) -> None:
        checkerboard = np.zeros((40, 40, 3), dtype=np.uint8)
        checkerboard[::2, ::2] = 255
        solid = np.full((40, 40, 3), 128, dtype=np.uint8)
        assert _hamming_distance(
            _compute_average_hash(checkerboard), _compute_average_hash(solid)
        ) > 8


class TestCheckDuplicate:
    def test_no_siblings_passes(self) -> None:
        result = _check_duplicate("a" * 64, (), _config())
        assert result["passed"] is True

    def test_close_hash_rejects_naming_conflicting_pose(self) -> None:
        sibling = SiblingSignature(
            pose_type="RIGHT_PROFILE", content_hash="0" * 64, identity_signature=None
        )
        result = _check_duplicate("0" * 63 + "1", (sibling,), _config())
        assert result["passed"] is False
        assert "RIGHT_PROFILE" in result["detail"]

    def test_far_hash_passes(self) -> None:
        sibling = SiblingSignature(
            pose_type="RIGHT_PROFILE", content_hash="0" * 64, identity_signature=None
        )
        assert _hamming_distance("f" * 64, "0" * 64) > _config().duplicate_hash_max_distance

        result = _check_duplicate("f" * 64, (sibling,), _config())

        assert result["passed"] is True


class TestFaceIdentitySignature:
    def test_top_of_head_has_no_signature(self) -> None:
        assert _face_identity_signature("TOP_OF_HEAD", _landmarks(), 0.4, 0.6) is None

    def test_frontal_pose_returns_nonempty_vector(self) -> None:
        signature = _face_identity_signature("FRONT_FACE", _landmarks(), 0.4, 0.6)
        assert signature is not None
        assert len(signature) == 5

    def test_profile_pose_returns_nonempty_vector(self) -> None:
        signature = _face_identity_signature("LEFT_PROFILE", _landmarks(), 0.4, 0.6)
        assert signature is not None
        assert len(signature) == 2


class TestCheckIdentity:
    def test_top_of_head_always_passes(self) -> None:
        result = _check_identity(None, "TOP_OF_HEAD", (), _config())
        assert result["passed"] is True

    def test_no_comparable_siblings_passes(self) -> None:
        result = _check_identity([0.1, 0.2, 0.3, 0.4, 0.5], "FRONT_FACE", (), _config())
        assert result["passed"] is True

    def test_matching_sibling_in_same_family_passes(self) -> None:
        sibling = SiblingSignature(
            pose_type="SMILE", content_hash="a" * 64, identity_signature=[0.1, 0.2, 0.3, 0.4, 0.5]
        )
        result = _check_identity(
            [0.101, 0.199, 0.301, 0.399, 0.5], "FRONT_FACE", (sibling,), _config()
        )
        assert result["passed"] is True

    def test_mismatched_sibling_in_same_family_rejects(self) -> None:
        sibling = SiblingSignature(
            pose_type="SMILE", content_hash="a" * 64, identity_signature=[0.1, 0.2, 0.3, 0.4, 0.5]
        )
        result = _check_identity([0.9, 0.9, 0.9, 0.9, 0.9], "FRONT_FACE", (sibling,), _config())
        assert result["passed"] is False
        assert "SMILE" in result["detail"]

    def test_sibling_in_different_family_is_ignored(self) -> None:
        """A profile sibling's ratios aren't comparable to a frontal signature."""
        sibling = SiblingSignature(
            pose_type="LEFT_PROFILE", content_hash="a" * 64, identity_signature=[0.9, 0.9]
        )
        result = _check_identity([0.1, 0.2, 0.3, 0.4, 0.5], "FRONT_FACE", (sibling,), _config())
        assert result["passed"] is True

    def test_opposite_profile_sibling_is_ignored(self) -> None:
        """LEFT_PROFILE vs RIGHT_PROFILE projection ratios aren't comparable."""
        sibling = SiblingSignature(
            pose_type="LEFT_PROFILE", content_hash="a" * 64, identity_signature=[0.9, 0.9]
        )
        result = _check_identity([0.1, 0.2], "RIGHT_PROFILE", (sibling,), _config())
        assert result["passed"] is True

    def test_same_profile_pose_mismatch_still_rejects(self) -> None:
        sibling = SiblingSignature(
            pose_type="RIGHT_PROFILE", content_hash="a" * 64, identity_signature=[0.1, 0.2]
        )
        result = _check_identity([0.9, 0.9], "RIGHT_PROFILE", (sibling,), _config())
        assert result["passed"] is False
        assert "RIGHT_PROFILE" in result["detail"]
